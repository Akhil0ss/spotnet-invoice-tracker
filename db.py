"""Dual-mode persistence (local SQLite or Supabase/PostgreSQL via DATABASE_URL)."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

IST = ZoneInfo("Asia/Kolkata")
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
DB_PATH = BASE_DIR / "invoices.db"


def _database_url() -> str:
    return (os.getenv("DATABASE_URL") or "").strip()


def is_postgres() -> bool:
    url = _database_url().lower()
    return url.startswith("postgres://") or url.startswith("postgresql://")


class _DBWrapper:
    """Uniform execute/fetchall/fetchone wrapper across SQLite (?) and Postgres (%s)."""

    def __init__(self, conn: Any, pg: bool) -> None:
        self._conn = conn
        self._pg = pg

    def _sql(self, query: str) -> str:
        return query.replace("?", "%s") if self._pg else query

    def execute(self, query: str, params: tuple[Any, ...] | list[Any] = ()) -> Any:
        q = self._sql(query)
        if self._pg:
            cur = self._conn.cursor()
            cur.execute(q, tuple(params))
            return cur
        return self._conn.execute(q, tuple(params))

    def fetchone(self, query: str, params: tuple[Any, ...] | list[Any] = ()) -> dict[str, Any] | None:
        cur = self.execute(query, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None

    def fetchall(self, query: str, params: tuple[Any, ...] | list[Any] = ()) -> list[dict[str, Any]]:
        cur = self.execute(query, params)
        return [dict(r) for r in cur.fetchall()]


@contextmanager
def get_conn() -> Iterator[_DBWrapper]:
    if is_postgres():
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(_database_url(), row_factory=dict_row) as conn:
            yield _DBWrapper(conn, pg=True)
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield _DBWrapper(conn, pg=False)
            conn.commit()
        finally:
            conn.close()


def init_db() -> None:
    pk_col = "SERIAL PRIMARY KEY" if is_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with get_conn() as db:
        db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS invoices (
                id {pk_col},
                jaze_invoice_id TEXT NOT NULL UNIQUE,
                username TEXT NOT NULL,
                invoice_date TEXT NOT NULL,
                month_key TEXT NOT NULL,
                custom_rate DOUBLE PRECISION,
                is_paid INTEGER NOT NULL DEFAULT 0,
                raw_json TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_month ON invoices(month_key)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_username ON invoices(username)")
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS user_rates (
                username TEXT PRIMARY KEY,
                custom_rate DOUBLE PRECISION NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )


def now_ist_iso() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def get_setting(key: str, default: str = "") -> str:
    with get_conn() as db:
        row = db.fetchone("SELECT value FROM app_settings WHERE key = ?", (key,))
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as db:
        db.execute(
            """
            INSERT INTO app_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )


def upsert_invoices(items: list[dict[str, Any]]) -> tuple[int, int]:
    """Insert new invoices in batch without duplicating existing jaze_invoice_id."""
    if not items:
        return 0, 0

    now_str = now_ist_iso()
    default_rate_str = get_setting("default_rate", "")
    default_rate = float(default_rate_str) if default_rate_str else None

    normalized: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for item in items:
        inv_id = str(item["jaze_invoice_id"]).strip()
        if not inv_id or inv_id in seen_ids:
            continue
        seen_ids.add(inv_id)
        inv_date = str(item["invoice_date"]).strip()[:10]
        normalized.append(
            {
                "jaze_invoice_id": inv_id,
                "username": str(item["username"]).strip(),
                "invoice_date": inv_date,
                "month_key": inv_date[:7] if len(inv_date) >= 7 else datetime.now(IST).strftime("%Y-%m"),
                "raw": json.dumps(item.get("raw", {}), ensure_ascii=False),
            }
        )

    if not normalized:
        return 0, 0

    with get_conn() as db:
        inv_ids = [n["jaze_invoice_id"] for n in normalized]
        placeholders = ",".join("?" for _ in inv_ids)
        existing_rows = db.fetchall(
            f"SELECT jaze_invoice_id FROM invoices WHERE jaze_invoice_id IN ({placeholders})",
            inv_ids,
        )
        existing_ids = {r["jaze_invoice_id"] for r in existing_rows}

        to_insert = [n for n in normalized if n["jaze_invoice_id"] not in existing_ids]
        skipped = len(normalized) - len(to_insert)
        if not to_insert:
            return 0, skipped

        rate_rows = db.fetchall("SELECT username, custom_rate FROM user_rates")
        rate_map = {r["username"]: float(r["custom_rate"]) for r in rate_rows}

        values = [
            (
                n["jaze_invoice_id"],
                n["username"],
                n["invoice_date"],
                n["month_key"],
                rate_map.get(n["username"], default_rate),
                n["raw"],
                now_str,
            )
            for n in to_insert
        ]

        insert_sql = db._sql(
            """
            INSERT INTO invoices (
                jaze_invoice_id, username, invoice_date, month_key,
                custom_rate, is_paid, raw_json, created_at
            ) VALUES (?, ?, ?, ?, ?, 0, ?, ?)
            ON CONFLICT(jaze_invoice_id) DO NOTHING
            """
        )
        if db._pg:
            with db._conn.cursor() as cur:
                cur.executemany(insert_sql, values)
        else:
            db._conn.executemany(insert_sql, values)

    return len(to_insert), skipped


def update_custom_rate(
    invoice_id: int, rate: float | None, apply_to_all_months: bool = False
) -> dict[str, Any] | None:
    """Update custom_rate on the invoice, persist for future months, and backfill old records."""
    now_str = now_ist_iso()
    with get_conn() as db:
        row = db.fetchone("SELECT * FROM invoices WHERE id = ?", (invoice_id,))
        if not row:
            return None

        username = row["username"]
        db.execute("UPDATE invoices SET custom_rate = ? WHERE id = ?", (rate, invoice_id))

        if rate is not None:
            db.execute(
                """
                INSERT INTO user_rates (username, custom_rate, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(username) DO UPDATE SET
                    custom_rate = excluded.custom_rate,
                    updated_at = excluded.updated_at
                """,
                (username, rate, now_str),
            )
            if apply_to_all_months:
                db.execute(
                    "UPDATE invoices SET custom_rate = ? WHERE username = ?",
                    (rate, username),
                )
            else:
                db.execute(
                    "UPDATE invoices SET custom_rate = ? WHERE username = ? AND custom_rate IS NULL",
                    (rate, username),
                )

        return db.fetchone("SELECT * FROM invoices WHERE id = ?", (invoice_id,))


def set_default_rate(rate: float | None, backfill_empty: bool = True) -> int:
    set_setting("default_rate", "" if rate is None else str(rate))
    if rate is not None and backfill_empty:
        with get_conn() as db:
            cur = db.execute(
                "UPDATE invoices SET custom_rate = ? WHERE custom_rate IS NULL", (rate,)
            )
            return cur.rowcount
    return 0


def set_paid_status(invoice_id: int, is_paid: bool) -> dict[str, Any] | None:
    with get_conn() as db:
        row = db.fetchone("SELECT id FROM invoices WHERE id = ?", (invoice_id,))
        if not row:
            return None
        db.execute(
            "UPDATE invoices SET is_paid = ? WHERE id = ?", (1 if is_paid else 0, invoice_id)
        )
        return db.fetchone("SELECT * FROM invoices WHERE id = ?", (invoice_id,))


def set_bulk_paid_status(invoice_ids: list[int], is_paid: bool) -> int:
    if not invoice_ids:
        return 0
    placeholders = ",".join("?" for _ in invoice_ids)
    with get_conn() as db:
        cur = db.execute(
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

    with get_conn() as db:
        return db.fetchall(query, params)


def get_latest_invoice_date() -> str | None:
    with get_conn() as db:
        row = db.fetchone("SELECT MAX(invoice_date) AS max_date FROM invoices")
        return row["max_date"] if row and row["max_date"] else None


def get_year_invoices(year: str) -> list[dict[str, Any]]:
    with get_conn() as db:
        return db.fetchall(
            "SELECT id, jaze_invoice_id, username, invoice_date, month_key, custom_rate, is_paid, created_at "
            "FROM invoices WHERE month_key LIKE ? ORDER BY invoice_date ASC, id ASC",
            (f"{year}-%",),
        )


def cleanup_year_invoices(year: str) -> int:
    """Delete invoices for the given year while keeping user_rates and app_settings intact."""
    with get_conn() as db:
        cur = db.execute("DELETE FROM invoices WHERE month_key LIKE ?", (f"{year}-%",))
        return cur.rowcount


def get_analytics(month_key: str) -> dict[str, Any]:
    year = month_key[:4] if len(month_key) >= 4 else datetime.now(IST).strftime("%Y")
    with get_conn() as db:
        row = db.fetchone(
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
        )

        trend_rows = db.fetchall(
            """
            SELECT
                month_key,
                COUNT(*) AS total_count,
                COALESCE(SUM(COALESCE(custom_rate, 0)), 0) AS total_amount,
                COALESCE(SUM(CASE WHEN is_paid = 1 THEN COALESCE(custom_rate, 0) ELSE 0 END), 0) AS paid_amount
            FROM invoices
            WHERE month_key LIKE ?
            GROUP BY month_key
            ORDER BY month_key ASC
            """,
            (f"{year}-%",),
        )

    by_month = {t["month_key"]: t for t in trend_rows}
    full_year_trend = [
        by_month.get(
            f"{year}-{m:02d}",
            {"month_key": f"{year}-{m:02d}", "total_count": 0, "total_amount": 0.0, "paid_amount": 0.0},
        )
        for m in range(1, 13)
    ]

    assert row is not None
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
        "trend": full_year_trend,
    }


def get_available_months() -> list[str]:
    current_month = datetime.now(IST).strftime("%Y-%m")
    with get_conn() as db:
        rows = db.fetchall("SELECT DISTINCT month_key FROM invoices ORDER BY month_key DESC")
        months = [r["month_key"] for r in rows]
    if current_month not in months:
        months.insert(0, current_month)
    return months


def delete_invoice(invoice_id: int) -> bool:
    with get_conn() as db:
        cur = db.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))
        return cur.rowcount > 0
