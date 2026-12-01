"""SQLite persistence for Jaze monthly invoices, analytics, and sticky per-user custom rates."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
DB_PATH = Path(__file__).resolve().parent / "invoices.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                jaze_invoice_id TEXT NOT NULL UNIQUE,
                username TEXT NOT NULL,
                invoice_date TEXT NOT NULL,
                month_key TEXT NOT NULL,
                custom_rate REAL,
                is_paid INTEGER NOT NULL DEFAULT 0,
                raw_json TEXT,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_invoices_month ON invoices(month_key);
            CREATE INDEX IF NOT EXISTS idx_invoices_username ON invoices(username);

            CREATE TABLE IF NOT EXISTS user_rates (
                username TEXT PRIMARY KEY,
                custom_rate REAL NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )


def now_ist_iso() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def get_setting(key: str, default: str = "") -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO app_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )


def upsert_invoices(items: list[dict[str, Any]]) -> tuple[int, int]:
    """Insert new invoices without duplicating existing jaze_invoice_id.

    Applies saved per-user custom_rate (or global default_rate if set),
    so both today's and old months' fetched records get the persistent rate.
    """
    inserted = 0
    skipped = 0
    now_str = now_ist_iso()
    default_rate_str = get_setting("default_rate", "")
    default_rate = float(default_rate_str) if default_rate_str else None

    with get_conn() as conn:
        for item in items:
            inv_id = str(item["jaze_invoice_id"]).strip()
            username = str(item["username"]).strip()
            inv_date = str(item["invoice_date"]).strip()[:10]
            month_key = inv_date[:7] if len(inv_date) >= 7 else datetime.now(IST).strftime("%Y-%m")

            exists = conn.execute(
                "SELECT 1 FROM invoices WHERE jaze_invoice_id = ?", (inv_id,)
            ).fetchone()
            if exists:
                skipped += 1
                continue

            rate_row = conn.execute(
                "SELECT custom_rate FROM user_rates WHERE username = ?", (username,)
            ).fetchone()
            rate = float(rate_row["custom_rate"]) if rate_row else default_rate

            conn.execute(
                """
                INSERT INTO invoices (
                    jaze_invoice_id, username, invoice_date, month_key,
                    custom_rate, is_paid, raw_json, created_at
                ) VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    inv_id,
                    username,
                    inv_date,
                    month_key,
                    rate,
                    json.dumps(item.get("raw", {}), ensure_ascii=False),
                    now_str,
                ),
            )
            inserted += 1

    return inserted, skipped


def update_custom_rate(
    invoice_id: int, rate: float | None, apply_to_all_months: bool = False
) -> dict[str, Any] | None:
    """Update custom_rate on the invoice, persist for future months, and backfill old records."""
    now_str = now_ist_iso()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not row:
            return None

        username = row["username"]
        conn.execute("UPDATE invoices SET custom_rate = ? WHERE id = ?", (rate, invoice_id))

        if rate is not None:
            conn.execute(
                """
                INSERT INTO user_rates (username, custom_rate, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(username) DO UPDATE SET
                    custom_rate = excluded.custom_rate,
                    updated_at = excluded.updated_at
                """,
                (username, rate, now_str),
            )
            if apply_to_all_months:
                conn.execute(
                    "UPDATE invoices SET custom_rate = ? WHERE username = ?",
                    (rate, username),
                )
            else:
                # Automatically fill any old/other records for this user that don't have a rate yet
                conn.execute(
                    "UPDATE invoices SET custom_rate = ? WHERE username = ? AND custom_rate IS NULL",
                    (rate, username),
                )

        updated = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        return dict(updated) if updated else None


def set_default_rate(rate: float | None, backfill_empty: bool = True) -> int:
    """Set global default custom rate and optionally backfill all NULL custom_rate rows."""
    set_setting("default_rate", "" if rate is None else str(rate))
    if rate is not None and backfill_empty:
        with get_conn() as conn:
            cur = conn.execute(
                "UPDATE invoices SET custom_rate = ? WHERE custom_rate IS NULL", (rate,)
            )
            return cur.rowcount
    return 0


def set_paid_status(invoice_id: int, is_paid: bool) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE invoices SET is_paid = ? WHERE id = ?", (1 if is_paid else 0, invoice_id)
        )
        updated = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        return dict(updated) if updated else None


def set_bulk_paid_status(invoice_ids: list[int], is_paid: bool) -> int:
    if not invoice_ids:
        return 0
    placeholders = ",".join("?" for _ in invoice_ids)
    with get_conn() as conn:
        cur = conn.execute(
            f"UPDATE invoices SET is_paid = ? WHERE id IN ({placeholders})",
            [1 if is_paid else 0, *invoice_ids],
        )
        return cur.rowcount


def get_monthly_invoices(
    month_key: str, search: str = "", status: str = "all"
) -> list[dict[str, Any]]:
    query = (
        "SELECT id, jaze_invoice_id, username, invoice_date, month_key, "
        "custom_rate, is_paid, created_at FROM invoices WHERE month_key = ?"
    )
    params: list[Any] = [month_key]

    if search.strip():
        query += " AND (username LIKE ? OR jaze_invoice_id LIKE ?)"
        like = f"%{search.strip()}%"
        params.extend([like, like])

    if status == "paid":
        query += " AND is_paid = 1"
    elif status == "unpaid":
        query += " AND is_paid = 0"

    query += " ORDER BY invoice_date ASC, id ASC"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def get_analytics(month_key: str) -> dict[str, Any]:
    """Return compact monthly analytics + 6-month trend."""
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_count,
                COALESCE(SUM(CASE WHEN is_paid = 1 THEN 1 ELSE 0 END), 0) AS paid_count,
                COALESCE(SUM(CASE WHEN is_paid = 0 THEN 1 ELSE 0 END), 0) AS unpaid_count,
                COALESCE(SUM(COALESCE(custom_rate, 0)), 0) AS total_amount,
                COALESCE(SUM(CASE WHEN is_paid = 1 THEN COALESCE(custom_rate, 0) ELSE 0 END), 0) AS paid_amount,
                COALESCE(SUM(CASE WHEN is_paid = 0 THEN COALESCE(custom_rate, 0) ELSE 0 END), 0) AS unpaid_amount,
                COALESCE(SUM(CASE WHEN custom_rate IS NULL THEN 1 ELSE 0 END), 0) AS missing_rate_count
            FROM invoices
            WHERE month_key = ?
            """,
            (month_key,),
        ).fetchone()

        trend_rows = conn.execute(
            """
            SELECT
                month_key,
                COUNT(*) AS total_count,
                COALESCE(SUM(COALESCE(custom_rate, 0)), 0) AS total_amount,
                COALESCE(SUM(CASE WHEN is_paid = 1 THEN COALESCE(custom_rate, 0) ELSE 0 END), 0) AS paid_amount
            FROM invoices
            GROUP BY month_key
            ORDER BY month_key DESC
            LIMIT 6
            """
        ).fetchall()

    total_count = int(row["total_count"])
    paid_count = int(row["paid_count"])
    total_amount = float(row["total_amount"])
    paid_amount = float(row["paid_amount"])

    return {
        "month_key": month_key,
        "total_count": total_count,
        "paid_count": paid_count,
        "unpaid_count": int(row["unpaid_count"]),
        "total_amount": round(total_amount, 2),
        "paid_amount": round(paid_amount, 2),
        "unpaid_amount": round(float(row["unpaid_amount"]), 2),
        "missing_rate_count": int(row["missing_rate_count"]),
        "collection_pct": round((paid_count / total_count * 100) if total_count else 0.0, 1),
        "amount_pct": round((paid_amount / total_amount * 100) if total_amount else 0.0, 1),
        "trend": [dict(t) for t in reversed(trend_rows)],
    }


def get_available_months() -> list[str]:
    current_month = datetime.now(IST).strftime("%Y-%m")
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT month_key FROM invoices ORDER BY month_key DESC"
        ).fetchall()
        months = [r["month_key"] for r in rows]
    if current_month not in months:
        months.insert(0, current_month)
    return months


def delete_invoice(invoice_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))
        return cur.rowcount > 0
