"""Dual-mode persistence (local SQLite or Supabase/PostgreSQL) with connection reuse and server-side pagination."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterator
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

IST = ZoneInfo("Asia/Kolkata")
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
DB_PATH = BASE_DIR / "invoices.db"

_PG_CONN: Any = None
_DB_INITIALIZED = False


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
            cur.execute(q, tuple(params) if params else None)
            return cur
        return self._conn.execute(q, tuple(params))

    def fetchone(self, query: str, params: tuple[Any, ...] | list[Any] = ()) -> dict[str, Any] | None:
        cur = self.execute(query, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None

    def fetchall(self, query: str, params: tuple[Any, ...] | list[Any] = ()) -> list[dict[str, Any]]:
        cur = self.execute(query, params)
        return [dict(r) for r in cur.fetchall()]


def _get_pg_conn() -> Any:
    global _PG_CONN
    import psycopg
    from psycopg.rows import dict_row

    if _PG_CONN is not None:
        try:
            if not _PG_CONN.closed:
                return _PG_CONN
        except Exception:
            pass
    _PG_CONN = psycopg.connect(
        _database_url(),
        row_factory=dict_row,
        autocommit=True,
        connect_timeout=10,
    )
    return _PG_CONN


@contextmanager
def get_conn() -> Iterator[_DBWrapper]:
    if is_postgres():
        global _PG_CONN
        try:
            conn = _get_pg_conn()
            yield _DBWrapper(conn, pg=True)
        except Exception:
            _PG_CONN = None
            raise
    else:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield _DBWrapper(conn, pg=False)
            conn.commit()
        finally:
            conn.close()


def ensure_init() -> None:
    global _DB_INITIALIZED
    if not _DB_INITIALIZED:
        init_db()


def format_bill_no(invoice_date: str, seq: int) -> str:
    """Format monthly sequential bill number as SPOT-DDMMNUMBER (e.g., SPOT-0111001)."""
    parts = str(invoice_date or "")[:10].split("-")
    dd = parts[2].zfill(2) if len(parts) == 3 and parts[2].isdigit() else "01"
    mm = parts[1].zfill(2) if len(parts) == 3 and parts[1].isdigit() else "01"
    return f"SPOT-{dd}{mm}{seq:03d}"


def _extract_bill_seq(bill_no: str | None) -> int:
    s = str(bill_no or "").strip()
    if len(s) >= 10 and s.startswith("SPOT-") and s[9:].isdigit():
        return int(s[9:])
    return 0


def _ensure_bill_no_column(db: _DBWrapper) -> None:
    if db._pg:
        db.execute("ALTER TABLE invoices ADD COLUMN IF NOT EXISTS bill_no TEXT")
    else:
        cols = db.fetchall("PRAGMA table_info(invoices)")
        if not any(c["name"] == "bill_no" for c in cols):
            db.execute("ALTER TABLE invoices ADD COLUMN bill_no TEXT")
    db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_bill_no ON invoices(bill_no)")


def _backfill_missing_bill_numbers(db: _DBWrapper) -> None:
    missing_months = db.fetchall(
        "SELECT DISTINCT month_key FROM invoices "
        "WHERE bill_no IS NULL OR bill_no = '' OR substr(bill_no, 1, 5) <> 'SPOT-'"
    )
    if not missing_months:
        return

    updates: list[tuple[str, int]] = []
    for m_row in missing_months:
        mk = m_row["month_key"]
        existing_rows = db.fetchall(
            "SELECT bill_no FROM invoices WHERE month_key = ? AND substr(COALESCE(bill_no, ''), 1, 5) = 'SPOT-'",
            (mk,),
        )
        seq = max((_extract_bill_seq(r["bill_no"]) for r in existing_rows), default=0)
        pending_rows = db.fetchall(
            "SELECT id, invoice_date FROM invoices "
            "WHERE month_key = ? AND (bill_no IS NULL OR bill_no = '' OR substr(bill_no, 1, 5) <> 'SPOT-') "
            "ORDER BY invoice_date ASC, id ASC",
            (mk,),
        )
        for r in pending_rows:
            seq += 1
            updates.append((format_bill_no(r["invoice_date"], seq), int(r["id"])))

    if updates:
        if db._pg:
            vals = ",".join("(%s, %s::integer)" for _ in updates)
            flat = [x for pair in updates for x in pair]
            with db._conn.cursor() as cur:
                cur.execute(
                    f"UPDATE invoices AS inv SET bill_no = v.b FROM (VALUES {vals}) AS v(b, id) WHERE inv.id = v.id",
                    flat,
                )
        else:
            db._conn.executemany("UPDATE invoices SET bill_no = ? WHERE id = ?", updates)


def init_db() -> None:
    global _DB_INITIALIZED
    pk_col = "SERIAL PRIMARY KEY" if is_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with get_conn() as db:
        db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS invoices (
                id {pk_col},
                jaze_invoice_id TEXT NOT NULL UNIQUE,
                bill_no TEXT,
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
        _ensure_bill_no_column(db)
        db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_month_date ON invoices(month_key, invoice_date, id)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_username ON invoices(username)")
        _backfill_missing_bill_numbers(db)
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
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS customer_profiles (
                username TEXT PRIMARY KEY,
                bill_name TEXT NOT NULL DEFAULT '',
                bill_address TEXT NOT NULL DEFAULT '',
                bill_phone TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            )
            """
        )
    _DB_INITIALIZED = True


def now_ist_iso() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def _get_setting_with(db: _DBWrapper, key: str, default: str = "") -> str:
    row = db.fetchone("SELECT value FROM app_settings WHERE key = ?", (key,))
    return row["value"] if row else default


def get_setting(key: str, default: str = "") -> str:
    ensure_init()
    with get_conn() as db:
        return _get_setting_with(db, key, default)


def set_setting(key: str, value: str) -> None:
    ensure_init()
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
    ensure_init()
    if not items:
        return 0, 0

    now_str = now_ist_iso()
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
            }
        )

    if not normalized:
        return 0, 0

    with get_conn() as db:
        default_rate_str = _get_setting_with(db, "default_rate", "")
        default_rate = float(default_rate_str) if default_rate_str else None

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

        to_insert.sort(key=lambda n: (n["invoice_date"], n["jaze_invoice_id"]))
        month_keys = sorted({n["month_key"] for n in to_insert})
        mk_placeholders = ",".join("?" for _ in month_keys)
        bill_rows = db.fetchall(
            f"SELECT month_key, bill_no FROM invoices WHERE month_key IN ({mk_placeholders}) "
            "AND substr(COALESCE(bill_no, ''), 1, 5) = 'SPOT-'",
            month_keys,
        )
        month_seq: dict[str, int] = {mk: 0 for mk in month_keys}
        for br in bill_rows:
            mk = br["month_key"]
            seq_val = _extract_bill_seq(br["bill_no"])
            if seq_val > month_seq.get(mk, 0):
                month_seq[mk] = seq_val

        rate_rows = db.fetchall("SELECT username, custom_rate FROM user_rates")
        rate_map = {r["username"]: float(r["custom_rate"]) for r in rate_rows}

        values = []
        for n in to_insert:
            mk = n["month_key"]
            month_seq[mk] = month_seq.get(mk, 0) + 1
            bill_no = format_bill_no(n["invoice_date"], month_seq[mk])
            values.append(
                (
                    n["jaze_invoice_id"],
                    bill_no,
                    n["username"],
                    n["invoice_date"],
                    mk,
                    rate_map.get(n["username"], default_rate),
                    "{}",
                    now_str,
                )
            )

        insert_sql = db._sql(
            """
            INSERT INTO invoices (
                jaze_invoice_id, bill_no, username, invoice_date, month_key,
                custom_rate, is_paid, raw_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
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
    invoice_id: int,
    rate: float | None,
    apply_to_all_months: bool = False,
    scope: str = "default",
) -> dict[str, Any] | None:
    """Update custom_rate on the invoice with explicit scope (this_only, default, all_months)."""
    ensure_init()
    now_str = now_ist_iso()
    effective_scope = "all_months" if apply_to_all_months else scope
    with get_conn() as db:
        row = db.fetchone("SELECT * FROM invoices WHERE id = ?", (invoice_id,))
        if not row:
            return None

        username = row["username"]
        db.execute("UPDATE invoices SET custom_rate = ? WHERE id = ?", (rate, invoice_id))

        if rate is not None and effective_scope != "this_only":
            db.execute(
                """
                INSERT INTO user_rates (username, custom_rate, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(username) DO UPDATE SET
                    custom_rate = excluded.custom_rate,
                    updated_at = excluded.updated_at
                """,
                (username, rate, now_str),
            )
            if effective_scope == "all_months":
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


def set_paid_status(invoice_id: int, is_paid: bool) -> dict[str, Any] | None:
    ensure_init()
    with get_conn() as db:
        row = db.fetchone("SELECT id FROM invoices WHERE id = ?", (invoice_id,))
        if not row:
            return None
        db.execute(
            "UPDATE invoices SET is_paid = ? WHERE id = ?", (1 if is_paid else 0, invoice_id)
        )
        return db.fetchone("SELECT * FROM invoices WHERE id = ?", (invoice_id,))


def set_bulk_paid_status(invoice_ids: list[int], is_paid: bool) -> int:
    ensure_init()
    if not invoice_ids:
        return 0
    placeholders = ",".join("?" for _ in invoice_ids)
    with get_conn() as db:
        cur = db.execute(
            f"UPDATE invoices SET is_paid = ? WHERE id IN ({placeholders})",
            [1 if is_paid else 0, *invoice_ids],
        )
        return cur.rowcount


def _build_where(
    month_key: str, search: str, status: str, date_range: str
) -> tuple[str, list[Any]]:
    clauses = ["i.month_key = ?"]
    params: list[Any] = [month_key]

    if search.strip():
        clauses.append("(LOWER(i.username) LIKE LOWER(?) OR LOWER(COALESCE(i.bill_no, '')) LIKE LOWER(?))")
        like = f"%{search.strip()}%"
        params.extend([like, like])

    if status == "paid":
        clauses.append("i.is_paid = 1")
    elif status == "unpaid":
        clauses.append("i.is_paid = 0")

    if date_range in ("today", "week"):
        today_dt = datetime.now(IST).date()
        today_str = today_dt.strftime("%Y-%m-%d")
        if date_range == "today":
            clauses.append("i.invoice_date = ?")
            params.append(today_str)
        else:
            week_str = (today_dt - timedelta(days=6)).strftime("%Y-%m-%d")
            clauses.append("i.invoice_date >= ? AND i.invoice_date <= ?")
            params.extend([week_str, today_str])

    return " AND ".join(clauses), params


def get_invoices_page(
    month_key: str,
    search: str = "",
    status: str = "all",
    date_range: str = "month",
    sort: str = "asc",
    page: int = 1,
    page_size: int = 10,
    include_analytics: bool = True,
) -> dict[str, Any]:
    """Fetch paginated invoices (10/page) + optional analytics in ONE single DB connection."""
    ensure_init()
    where_sql, params = _build_where(month_key, search, status, date_range)
    order_sql = "i.invoice_date DESC, i.id DESC" if sort == "desc" else "i.invoice_date ASC, i.id ASC"

    with get_conn() as db:
        cnt_row = db.fetchone(f"SELECT COUNT(*) AS cnt FROM invoices i WHERE {where_sql}", params)
        total = int(cnt_row["cnt"]) if cnt_row else 0

        select_cols = (
            "i.id, COALESCE(i.bill_no, '') AS bill_no, i.username, i.invoice_date, i.month_key, "
            "i.custom_rate, i.is_paid, "
            "COALESCE(cp.bill_name, '') AS bill_name, "
            "COALESCE(cp.bill_address, '') AS bill_address, "
            "COALESCE(cp.bill_phone, '') AS bill_phone"
        )
        from_join = "FROM invoices i LEFT JOIN customer_profiles cp ON cp.username = i.username"

        if page_size > 0:
            total_pages = max(1, (total + page_size - 1) // page_size)
            safe_page = min(max(1, page), total_pages)
            offset = (safe_page - 1) * page_size
            rows = db.fetchall(
                f"SELECT {select_cols} {from_join} WHERE {where_sql} ORDER BY {order_sql} LIMIT ? OFFSET ?",
                [*params, page_size, offset],
            )
        else:
            total_pages = 1
            safe_page = 1
            rows = db.fetchall(
                f"SELECT {select_cols} {from_join} WHERE {where_sql} ORDER BY {order_sql}",
                params,
            )

        analytics = _get_analytics_with(db, month_key) if include_analytics else None

    return {
        "month": month_key,
        "rows": rows,
        "total": total,
        "page": safe_page,
        "page_size": page_size,
        "total_pages": total_pages,
        "analytics": analytics,
    }


def upsert_customer_profile(
    username: str, bill_name: str, bill_address: str, bill_phone: str
) -> dict[str, Any]:
    ensure_init()
    now_str = now_ist_iso()
    uname = username.strip()
    b_name = bill_name.strip()
    b_addr = bill_address.strip()
    b_phone = bill_phone.strip()
    with get_conn() as db:
        db.execute(
            """
            INSERT INTO customer_profiles (username, bill_name, bill_address, bill_phone, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET
                bill_name = excluded.bill_name,
                bill_address = excluded.bill_address,
                bill_phone = excluded.bill_phone,
                updated_at = excluded.updated_at
            """,
            (uname, b_name, b_addr, b_phone, now_str),
        )
    return {
        "username": uname,
        "bill_name": b_name,
        "bill_address": b_addr,
        "bill_phone": b_phone,
    }


def get_monthly_invoices(
    month_key: str, search: str = "", status: str = "all"
) -> list[dict[str, Any]]:
    ensure_init()
    where_sql, params = _build_where(month_key, search, status, "month")
    with get_conn() as db:
        return db.fetchall(
            "SELECT i.id, COALESCE(i.bill_no, '') AS bill_no, i.username, i.invoice_date, i.month_key, "
            "i.custom_rate, i.is_paid, i.created_at "
            f"FROM invoices i WHERE {where_sql} ORDER BY i.invoice_date ASC, i.id ASC",
            params,
        )


def get_invoice_id_by_jaze_id(jaze_invoice_id: str) -> int | None:
    ensure_init()
    with get_conn() as db:
        row = db.fetchone(
            "SELECT id FROM invoices WHERE jaze_invoice_id = ?", (jaze_invoice_id,)
        )
        return int(row["id"]) if row else None


def get_latest_invoice_date() -> str | None:
    ensure_init()
    with get_conn() as db:
        row = db.fetchone("SELECT MAX(invoice_date) AS max_date FROM invoices")
        return row["max_date"] if row and row["max_date"] else None


def get_year_invoices(year: str) -> list[dict[str, Any]]:
    ensure_init()
    with get_conn() as db:
        return db.fetchall(
            "SELECT id, COALESCE(bill_no, '') AS bill_no, username, invoice_date, month_key, custom_rate, is_paid "
            "FROM invoices WHERE month_key LIKE ? ORDER BY invoice_date ASC, id ASC",
            (f"{year}-%",),
        )


def cleanup_year_invoices(year: str) -> int:
    """Delete invoices for the given year while keeping user_rates and app_settings intact."""
    ensure_init()
    with get_conn() as db:
        cur = db.execute("DELETE FROM invoices WHERE month_key LIKE ?", (f"{year}-%",))
        return cur.rowcount


def _get_analytics_with(db: _DBWrapper, month_key: str) -> dict[str, Any]:
    year = month_key[:4] if len(month_key) >= 4 else datetime.now(IST).strftime("%Y")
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


def get_analytics(month_key: str) -> dict[str, Any]:
    ensure_init()
    with get_conn() as db:
        return _get_analytics_with(db, month_key)


def get_invoice_by_id(invoice_id: int) -> dict[str, Any] | None:
    ensure_init()
    with get_conn() as db:
        return db.fetchone(
            "SELECT id, COALESCE(bill_no, '') AS bill_no, username, invoice_date, month_key, custom_rate, is_paid "
            "FROM invoices WHERE id = ?",
            (invoice_id,),
        )


def delete_invoice(invoice_id: int) -> bool:
    ensure_init()
    with get_conn() as db:
        cur = db.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))
        return cur.rowcount > 0
