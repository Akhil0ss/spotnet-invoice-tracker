"""Dual-mode persistence (local SQLite or Supabase/PostgreSQL) with connection reuse and server-side pagination."""

from __future__ import annotations

import calendar
import math
import os
import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

IST = ZoneInfo("Asia/Kolkata")
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
DB_PATH = BASE_DIR / "invoices.db"
VALID_PLAN_MONTHS = (1, 3, 6, 12)

_PG_CONN: Any = None
_PG_LOCK = threading.RLock()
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
            if not _PG_CONN.closed and not getattr(_PG_CONN, "broken", False):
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
        with _PG_LOCK:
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


def _ensure_plan_months_column(db: _DBWrapper) -> None:
    if db._pg:
        db.execute("ALTER TABLE invoices ADD COLUMN IF NOT EXISTS plan_months INTEGER NOT NULL DEFAULT 1")
        db.execute("ALTER TABLE invoices ADD COLUMN IF NOT EXISTS adv_valid_till TEXT DEFAULT ''")
        db.execute("ALTER TABLE invoices ADD COLUMN IF NOT EXISTS adv_parent_id INTEGER")
    else:
        cols = {c["name"] for c in db.fetchall("PRAGMA table_info(invoices)")}
        if "plan_months" not in cols:
            db.execute("ALTER TABLE invoices ADD COLUMN plan_months INTEGER NOT NULL DEFAULT 1")
        if "adv_valid_till" not in cols:
            db.execute("ALTER TABLE invoices ADD COLUMN adv_valid_till TEXT DEFAULT ''")
        if "adv_parent_id" not in cols:
            db.execute("ALTER TABLE invoices ADD COLUMN adv_parent_id INTEGER")
    db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_user_month ON invoices(username, month_key)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_adv_parent ON invoices(adv_parent_id)")


def _plan_duration_days(plan_months: int) -> int:
    return 365 if int(plan_months or 1) == 12 else max(1, int(plan_months or 1)) * 30


def _calc_valid_till(invoice_date: str, plan_months: int) -> str:
    try:
        d = date.fromisoformat(str(invoice_date or "")[:10])
    except ValueError:
        d = datetime.now(IST).date()
    return (d + timedelta(days=_plan_duration_days(plan_months))).isoformat()


def _add_months_to_date(invoice_date: str, offset_months: int) -> tuple[str, str]:
    try:
        d = date.fromisoformat(str(invoice_date or "")[:10])
    except ValueError:
        d = datetime.now(IST).date()
    total_m = (d.year * 12 + (d.month - 1)) + offset_months
    y, m_zero = divmod(total_m, 12)
    m = m_zero + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    target = date(y, m, day)
    iso = target.isoformat()
    return iso, iso[:7]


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
                plan_months INTEGER NOT NULL DEFAULT 1,
                adv_valid_till TEXT DEFAULT '',
                adv_parent_id INTEGER,
                raw_json TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        _ensure_bill_no_column(db)
        _ensure_plan_months_column(db)
        db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_month_date ON invoices(month_key, invoice_date, id)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_username ON invoices(username)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_invoices_unpaid_user ON invoices(is_paid, username)")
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
        db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS ledger_parties (
                id {pk_col},
                party_name TEXT NOT NULL,
                phone TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        db.execute(
            f"""
            CREATE TABLE IF NOT EXISTS ledger_entries (
                id {pk_col},
                party_id INTEGER,
                username TEXT NOT NULL DEFAULT '',
                entry_date TEXT NOT NULL,
                entry_type TEXT NOT NULL,
                amount DOUBLE PRECISION NOT NULL,
                payment_mode TEXT NOT NULL DEFAULT 'Cash',
                note TEXT NOT NULL DEFAULT '',
                invoice_id INTEGER,
                created_at TEXT NOT NULL
            )
            """
        )
        if is_postgres():
            db.execute("ALTER TABLE ledger_entries ADD COLUMN IF NOT EXISTS party_id INTEGER")
        else:
            lcols = db.fetchall("PRAGMA table_info(ledger_entries)")
            if not any(c["name"] == "party_id" for c in lcols):
                db.execute("ALTER TABLE ledger_entries ADD COLUMN party_id INTEGER")
        db.execute("CREATE INDEX IF NOT EXISTS idx_ledger_party_date ON ledger_entries(party_id, entry_date, id)")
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
        unames = sorted({n["username"] for n in to_insert})
        u_ph = ",".join("?" for _ in unames)

        rate_rows = db.fetchall("SELECT username, custom_rate FROM user_rates")
        rate_map = {r["username"]: float(r["custom_rate"]) for r in rate_rows}

        # Promote existing ADV-* carry-forward rows if Jaze later syncs a real invoice for a covered month,
        # OR convert expired ADV-* placeholder to Unpaid if real Jaze invoice date is past adv_valid_till.
        adv_placeholders = db.fetchall(
            f"SELECT id, username, month_key, COALESCE(adv_valid_till, '') AS adv_valid_till FROM invoices "
            f"WHERE username IN ({u_ph}) AND adv_parent_id IS NOT NULL "
            f"AND substr(COALESCE(jaze_invoice_id, ''), 1, 4) = 'ADV-'",
            unames,
        )
        adv_by_um = {(r["username"], r["month_key"]): r for r in adv_placeholders}

        remaining_insert: list[dict[str, Any]] = []
        for n in to_insert:
            adv_row = adv_by_um.pop((n["username"], n["month_key"]), None)
            if adv_row is not None:
                adv_row_id = int(adv_row["id"])
                vt = str(adv_row["adv_valid_till"] or "")
                if vt and n["invoice_date"] > vt:
                    db.execute(
                        "UPDATE invoices SET jaze_invoice_id = ?, invoice_date = ?, "
                        "is_paid = 0, plan_months = 1, adv_valid_till = '', adv_parent_id = NULL, custom_rate = ? "
                        "WHERE id = ?",
                        (n["jaze_invoice_id"], n["invoice_date"], rate_map.get(n["username"]), adv_row_id),
                    )
                else:
                    db.execute(
                        "UPDATE invoices SET jaze_invoice_id = ?, invoice_date = ? WHERE id = ?",
                        (n["jaze_invoice_id"], n["invoice_date"], adv_row_id),
                    )
            else:
                remaining_insert.append(n)

        if not remaining_insert:
            return len(to_insert), skipped

        # Check active advance coverage windows per user using MOST RECENT parent RC (invoice_date DESC, id DESC)
        # so an explicit shorter Valid Till overrides any older prior advance RC cleanly.
        active_adv_rows = db.fetchall(
            f"SELECT id, username, plan_months, COALESCE(adv_valid_till, '') AS adv_valid_till "
            f"FROM invoices WHERE username IN ({u_ph}) AND is_paid = 1 AND adv_parent_id IS NULL "
            f"AND COALESCE(plan_months, 1) > 1 AND COALESCE(adv_valid_till, '') <> '' "
            f"ORDER BY invoice_date DESC, id DESC",
            unames,
        )
        adv_window_by_u: dict[str, dict[str, Any]] = {}
        for ar in active_adv_rows:
            if ar["username"] not in adv_window_by_u:
                adv_window_by_u[ar["username"]] = ar

        month_keys = sorted({n["month_key"] for n in remaining_insert})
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

        values = []
        for n in remaining_insert:
            mk = n["month_key"]
            month_seq[mk] = month_seq.get(mk, 0) + 1
            bill_no = format_bill_no(n["invoice_date"], month_seq[mk])
            adv_cov = adv_window_by_u.get(n["username"])
            is_covered = bool(adv_cov and n["invoice_date"] <= adv_cov["adv_valid_till"])
            if is_covered:
                parent_ref = adv_cov["id"]
                values.append(
                    (
                        n["jaze_invoice_id"],
                        bill_no,
                        n["username"],
                        n["invoice_date"],
                        mk,
                        0.0,
                        1,
                        int(adv_cov["plan_months"]),
                        adv_cov["adv_valid_till"],
                        parent_ref,
                        "{}",
                        now_str,
                    )
                )
            else:
                values.append(
                    (
                        n["jaze_invoice_id"],
                        bill_no,
                        n["username"],
                        n["invoice_date"],
                        mk,
                        rate_map.get(n["username"], default_rate),
                        0,
                        1,
                        "",
                        None,
                        "{}",
                        now_str,
                    )
                )

        insert_sql = db._sql(
            """
            INSERT INTO invoices (
                jaze_invoice_id, bill_no, username, invoice_date, month_key,
                custom_rate, is_paid, plan_months, adv_valid_till, adv_parent_id, raw_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    "UPDATE invoices SET custom_rate = ? WHERE username = ? AND adv_parent_id IS NULL",
                    (rate, username),
                )
            else:
                db.execute(
                    "UPDATE invoices SET custom_rate = ? WHERE username = ? AND custom_rate IS NULL",
                    (rate, username),
                )

        return db.fetchone("SELECT * FROM invoices WHERE id = ?", (invoice_id,))


def _clear_advance_children(db: _DBWrapper, parent_row: dict[str, Any]) -> None:
    parent_id = int(parent_row["id"])
    db.execute(
        "DELETE FROM invoices WHERE adv_parent_id = ? AND substr(COALESCE(jaze_invoice_id, ''), 1, 4) = 'ADV-'",
        (parent_id,),
    )
    base = db.fetchone("SELECT custom_rate FROM user_rates WHERE username = ?", (parent_row["username"],))
    base_rate = float(base["custom_rate"]) if base else None
    db.execute(
        "UPDATE invoices SET is_paid = 0, plan_months = 1, adv_valid_till = '', adv_parent_id = NULL, "
        "custom_rate = COALESCE(?, custom_rate) WHERE adv_parent_id = ?",
        (base_rate, parent_id),
    )


def _apply_advance_coverage(
    db: _DBWrapper, parent_row: dict[str, Any], plan_months: int, valid_till: str, now_str: str
) -> None:
    parent_id = int(parent_row["id"])
    username = parent_row["username"]
    inv_date = parent_row["invoice_date"]
    for offset in range(1, plan_months):
        child_date, child_mk = _add_months_to_date(inv_date, offset)
        if child_date > valid_till:
            break
        existing = db.fetchone(
            "SELECT id, is_paid, custom_rate FROM invoices WHERE username = ? AND month_key = ? ORDER BY id ASC LIMIT 1",
            (username, child_mk),
        )
        if existing:
            db.execute(
                "UPDATE invoices SET is_paid = 1, plan_months = ?, adv_valid_till = ?, adv_parent_id = ?, custom_rate = 0 "
                "WHERE id = ? AND (is_paid = 0 OR adv_parent_id IS NOT NULL OR COALESCE(plan_months, 1) = 1)",
                (plan_months, valid_till, parent_id, int(existing["id"])),
            )
            continue

        bill_rows = db.fetchall(
            "SELECT bill_no FROM invoices WHERE month_key = ? AND substr(COALESCE(bill_no, ''), 1, 5) = 'SPOT-'",
            (child_mk,),
        )
        seq = max((_extract_bill_seq(r["bill_no"]) for r in bill_rows), default=0) + 1
        bill_no = format_bill_no(child_date, seq)
        db.execute(
            """
            INSERT INTO invoices (
                jaze_invoice_id, bill_no, username, invoice_date, month_key,
                custom_rate, is_paid, plan_months, adv_valid_till, adv_parent_id, raw_json, created_at
            ) VALUES (?, ?, ?, ?, ?, 0, 1, ?, ?, ?, '{}', ?)
            """,
            (f"ADV-{parent_id}-{child_mk}", bill_no, username, child_date, child_mk, plan_months, valid_till, parent_id, now_str),
        )


def set_paid_status(
    invoice_id: int,
    is_paid: bool,
    plan_months: int = 1,
    custom_rate: float | None = None,
    adv_valid_till: str | None = None,
) -> dict[str, Any] | None:
    ensure_init()
    now_str = now_ist_iso()
    pm = int(plan_months) if (is_paid and plan_months in VALID_PLAN_MONTHS) else 1
    with get_conn() as db:
        row = db.fetchone("SELECT * FROM invoices WHERE id = ?", (invoice_id,))
        if not row:
            return None

        if is_paid:
            if row.get("adv_parent_id") is None:
                _clear_advance_children(db, row)
            if pm > 1 and adv_valid_till and adv_valid_till.strip():
                vt_clean = adv_valid_till.strip()[:10]
                try:
                    date.fromisoformat(vt_clean)
                except ValueError as exc:
                    raise ValueError("Invalid Valid Till date") from exc
                if vt_clean < str(row["invoice_date"])[:10]:
                    raise ValueError("Valid Till date cannot be before invoice date")
                valid_till = vt_clean
            else:
                valid_till = _calc_valid_till(row["invoice_date"], pm) if pm > 1 else ""
            if custom_rate is not None:
                if not math.isfinite(custom_rate) or custom_rate < 0:
                    raise ValueError("Invalid amount")
                db.execute(
                    "UPDATE invoices SET is_paid = 1, plan_months = ?, adv_valid_till = ?, adv_parent_id = NULL, custom_rate = ? WHERE id = ?",
                    (pm, valid_till, float(custom_rate), invoice_id),
                )
            else:
                db.execute(
                    "UPDATE invoices SET is_paid = 1, plan_months = ?, adv_valid_till = ?, adv_parent_id = NULL WHERE id = ?",
                    (pm, valid_till, invoice_id),
                )
            updated_parent = db.fetchone("SELECT * FROM invoices WHERE id = ?", (invoice_id,))
            if pm > 1 and updated_parent:
                # Clear older future ADV- placeholders & revert real carried children past this Valid Till.
                uname_p = updated_parent["username"]
                db.execute(
                    "DELETE FROM invoices WHERE username = ? AND month_key > ? AND adv_parent_id IS NOT NULL "
                    "AND substr(COALESCE(jaze_invoice_id, ''), 1, 4) = 'ADV-'",
                    (uname_p, updated_parent["month_key"]),
                )
                base_u = db.fetchone("SELECT custom_rate FROM user_rates WHERE username = ?", (uname_p,))
                base_u_rate = float(base_u["custom_rate"]) if base_u else None
                db.execute(
                    "UPDATE invoices SET is_paid = 0, plan_months = 1, adv_valid_till = '', adv_parent_id = NULL, "
                    "custom_rate = COALESCE(?, custom_rate) "
                    "WHERE username = ? AND adv_parent_id IS NOT NULL AND invoice_date > ?",
                    (base_u_rate, uname_p, valid_till),
                )
                _apply_advance_coverage(db, updated_parent, pm, valid_till, now_str)
            return updated_parent

        if row.get("adv_parent_id") is None:
            _clear_advance_children(db, row)
            db.execute(
                "UPDATE invoices SET is_paid = 0, plan_months = 1, adv_valid_till = '' WHERE id = ?",
                (invoice_id,),
            )
        else:
            base = db.fetchone("SELECT custom_rate FROM user_rates WHERE username = ?", (row["username"],))
            restore_rate = float(base["custom_rate"]) if base and float(row.get("custom_rate") or 0) == 0 else row.get("custom_rate")
            db.execute(
                "UPDATE invoices SET is_paid = 0, plan_months = 1, adv_valid_till = '', adv_parent_id = NULL, custom_rate = ? WHERE id = ?",
                (restore_rate, invoice_id),
            )
        return db.fetchone("SELECT * FROM invoices WHERE id = ?", (invoice_id,))


def set_bulk_paid_status(invoice_ids: list[int], is_paid: bool, plan_months: int = 1) -> int:
    ensure_init()
    if not invoice_ids:
        return 0
    count = 0
    for inv_id in invoice_ids:
        if set_paid_status(inv_id, is_paid, plan_months=plan_months) is not None:
            count += 1
    return count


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
    elif status == "advance":
        clauses.append("i.is_paid = 1 AND COALESCE(i.plan_months, 1) > 1")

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
    page_size: int = 20,
    include_analytics: bool = True,
) -> dict[str, Any]:
    """Fetch paginated invoices (default 20/page) + optional analytics in ONE single DB connection."""
    ensure_init()
    where_sql, params = _build_where(month_key, search, status, date_range)
    order_sql = "i.invoice_date DESC, i.id DESC" if sort == "desc" else "i.invoice_date ASC, i.id ASC"

    with get_conn() as db:
        cnt_row = db.fetchone(f"SELECT COUNT(*) AS cnt FROM invoices i WHERE {where_sql}", params)
        total = int(cnt_row["cnt"]) if cnt_row else 0

        select_cols = (
            "i.id, COALESCE(i.bill_no, '') AS bill_no, i.username, i.invoice_date, i.month_key, "
            "i.custom_rate, i.is_paid, COALESCE(i.plan_months, 1) AS plan_months, "
            "COALESCE(i.adv_valid_till, '') AS adv_valid_till, i.adv_parent_id, "
            "ur.custom_rate AS unit_rate, "
            "COALESCE(cp.bill_name, '') AS bill_name, "
            "COALESCE(cp.bill_address, '') AS bill_address, "
            "COALESCE(cp.bill_phone, '') AS bill_phone"
        )
        from_join = (
            "FROM invoices i "
            "LEFT JOIN customer_profiles cp ON cp.username = i.username "
            "LEFT JOIN user_rates ur ON ur.username = i.username"
        )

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

        if rows:
            unames = sorted({r["username"] for r in rows})
            u_ph = ",".join("?" for _ in unames)
            unpaid_rows = db.fetchall(
                f"SELECT id, username, month_key, invoice_date, COALESCE(bill_no, '') AS bill_no, "
                f"COALESCE(custom_rate, 0) AS custom_rate FROM invoices "
                f"WHERE is_paid = 0 AND username IN ({u_ph}) ORDER BY invoice_date ASC, id ASC",
                unames,
            )
            unpaid_by_u: dict[str, list[dict[str, Any]]] = {}
            for ur in unpaid_rows:
                unpaid_by_u.setdefault(ur["username"], []).append(ur)
            for r in rows:
                r_mk = r["month_key"]
                r["prev_unpaid"] = [
                    {
                        "month_key": u["month_key"],
                        "bill_no": u["bill_no"],
                        "invoice_date": u["invoice_date"],
                        "amount": float(u["custom_rate"] or 0),
                    }
                    for u in unpaid_by_u.get(r["username"], [])
                    if u["month_key"] < r_mk and float(u["custom_rate"] or 0) > 0
                ]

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
            "i.custom_rate, i.is_paid, COALESCE(i.plan_months, 1) AS plan_months, i.created_at "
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
            "SELECT id, COALESCE(bill_no, '') AS bill_no, username, invoice_date, month_key, "
            "custom_rate, is_paid, COALESCE(plan_months, 1) AS plan_months "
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
            COALESCE(SUM(CASE WHEN is_paid = 1 AND COALESCE(plan_months, 1) > 1 THEN 1 ELSE 0 END), 0) AS adv_count,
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

    adv_rows = db.fetchall(
        """
        SELECT
            username,
            COALESCE(plan_months, 1) AS plan_months,
            invoice_date,
            COALESCE(adv_valid_till, '') AS adv_valid_till,
            custom_rate,
            CASE WHEN adv_parent_id IS NOT NULL THEN 1 ELSE 0 END AS is_carried
        FROM invoices
        WHERE month_key = ?
          AND is_paid = 1
          AND COALESCE(plan_months, 1) > 1
        ORDER BY COALESCE(adv_valid_till, invoice_date) ASC, username ASC
        """,
        (month_key,),
    )
    adv_m3 = sum(1 for r in adv_rows if int(r["plan_months"] or 1) == 3)
    adv_m6 = sum(1 for r in adv_rows if int(r["plan_months"] or 1) == 6)
    adv_m12 = sum(1 for r in adv_rows if int(r["plan_months"] or 1) == 12)
    adv_other = sum(1 for r in adv_rows if int(r["plan_months"] or 1) not in (1, 3, 6, 12))
    adv_amt = round(sum(float(r["custom_rate"] or 0) for r in adv_rows), 2)

    return {
        "month_key": month_key,
        "total_count": total_count,
        "paid_count": paid_count,
        "adv_count": int(row["adv_count"]),
        "unpaid_count": int(row["unpaid_count"]),
        "total_amount": round(total_amount, 2),
        "paid_amount": round(paid_amount, 2),
        "unpaid_amount": round(float(row["unpaid_amount"]), 2),
        "missing_rate_count": int(row["missing_rate_count"]),
        "collection_pct": round((paid_count / total_count * 100) if total_count else 0.0, 1),
        "amount_pct": round((paid_amount / total_amount * 100) if total_amount else 0.0, 1),
        "trend": full_year_trend,
        "adv_breakdown": {
            "total_count": len(adv_rows),
            "m3": adv_m3,
            "m6": adv_m6,
            "m12": adv_m12,
            "other": adv_other,
            "amount": adv_amt,
            "users": [
                {
                    "username": r["username"],
                    "plan_months": int(r["plan_months"] or 1),
                    "invoice_date": r["invoice_date"],
                    "adv_valid_till": r["adv_valid_till"] or "",
                    "custom_rate": r["custom_rate"],
                    "is_carried": bool(r["is_carried"]),
                }
                for r in adv_rows
            ],
        },
    }


def get_analytics(month_key: str) -> dict[str, Any]:
    ensure_init()
    with get_conn() as db:
        return _get_analytics_with(db, month_key)


def get_invoice_by_id(invoice_id: int) -> dict[str, Any] | None:
    ensure_init()
    with get_conn() as db:
        return db.fetchone(
            "SELECT id, COALESCE(bill_no, '') AS bill_no, username, invoice_date, month_key, "
            "custom_rate, is_paid, COALESCE(plan_months, 1) AS plan_months, "
            "COALESCE(adv_valid_till, '') AS adv_valid_till, adv_parent_id "
            "FROM invoices WHERE id = ?",
            (invoice_id,),
        )


def delete_invoice(invoice_id: int) -> bool:
    ensure_init()
    with get_conn() as db:
        cur = db.execute("DELETE FROM invoices WHERE id = ?", (invoice_id,))
        return cur.rowcount > 0


# --- Independent Business Ledger (Parties & Transactions CRUD — zero link to ISP Invoices) ---

def _compute_party_totals(party_entries: list[dict[str, Any]]) -> dict[str, Any]:
    total_due_billed = 0.0
    total_paid = 0.0
    total_cash_paid = 0.0
    total_discount = 0.0
    due_count = 0
    pay_count = 0

    for ent in party_entries:
        etype = ent["entry_type"]
        amt = float(ent["amount"] or 0.0)
        if etype == "due":
            total_due_billed += amt
            due_count += 1
        elif etype == "discount":
            total_paid += amt
            total_discount += amt
            pay_count += 1
        elif etype == "payment":
            total_paid += amt
            total_cash_paid += amt
            pay_count += 1

    total_due_billed = round(total_due_billed, 2)
    total_paid = round(total_paid, 2)
    total_cash_paid = round(total_cash_paid, 2)
    total_discount = round(total_discount, 2)
    net = round(total_due_billed - total_paid, 2)
    balance_due = round(max(0.0, net), 2)
    advance = round(max(0.0, -net), 2)

    if advance > 0:
        status = "advance"
    elif balance_due <= 0.009:
        status = "settled"
    elif total_paid > 0:
        status = "part_paid"
    else:
        status = "due"

    last_date = max((str(e["entry_date"]) for e in party_entries), default="")
    return {
        "entries_count": len(party_entries),
        "due_count": due_count,
        "pay_count": pay_count,
        "total_billed": total_due_billed,
        "total_paid": total_paid,
        "total_cash_paid": total_cash_paid,
        "total_discount": total_discount,
        "balance_due": balance_due,
        "advance": advance,
        "status": status,
        "last_activity": last_date,
    }


def _fetch_ledger_entries(db: _ConnWrap, party_id: int | None = None, year: str = "", month: str = "") -> list[dict[str, Any]]:
    mo = month.strip()[:7]
    yr = year.strip()[:4]
    clauses = ["party_id = ?" if party_id is not None else "party_id IS NOT NULL"]
    params: list[Any] = [party_id] if party_id is not None else []
    if mo:
        clauses.append("substr(entry_date, 1, 7) = ?")
        params.append(mo)
    elif yr:
        clauses.append("substr(entry_date, 1, 4) = ?")
        params.append(yr)
    where_sql = " AND ".join(clauses)
    return db.fetchall(
        "SELECT id, party_id, entry_date, entry_type, amount, payment_mode, note, created_at "
        f"FROM ledger_entries WHERE {where_sql} ORDER BY entry_date ASC, id ASC",
        tuple(params),
    )


def get_ledger_overview(
    year: str = "",
    month: str = "",
    search: str = "",
    status: str = "all",
) -> dict[str, Any]:
    ensure_init()
    mo = month.strip()[:7]
    yr = year.strip()[:4]
    with get_conn() as db:
        parties = db.fetchall(
            "SELECT id, party_name, phone, note, created_at FROM ledger_parties ORDER BY id ASC"
        )
        entries = _fetch_ledger_entries(db, party_id=None, year=yr, month=mo)

    ents_by_p: dict[int, list[dict[str, Any]]] = {}
    mode_map: dict[str, dict[str, Any]] = {}
    month_map: dict[str, dict[str, Any]] = {}

    for ent in entries:
        pid = int(ent["party_id"])
        ents_by_p.setdefault(pid, []).append(ent)
        etype = ent["entry_type"]
        amt = float(ent["amount"] or 0.0)
        mkey = str(ent["entry_date"] or "")[:7]
        if mkey:
            mb = month_map.setdefault(mkey, {"month_key": mkey, "due": 0.0, "paid": 0.0, "count": 0})
            mb["count"] += 1
            if etype == "due":
                mb["due"] = round(mb["due"] + amt, 2)
            elif etype in ("payment", "discount"):
                mb["paid"] = round(mb["paid"] + amt, 2)
        if etype == "payment":
            mode = (ent.get("payment_mode") or "Cash").strip() or "Cash"
            md = mode_map.setdefault(mode, {"mode": mode, "amount": 0.0, "count": 0})
            md["amount"] = round(md["amount"] + amt, 2)
            md["count"] += 1

    period_filtered = bool(mo or yr)
    rows_all: list[dict[str, Any]] = []
    for p in parties:
        pid = int(p["id"])
        p_ents = ents_by_p.get(pid, [])
        if period_filtered and not p_ents:
            continue
        calc = _compute_party_totals(p_ents)
        rows_all.append(
            {
                "id": pid,
                "party_name": p["party_name"],
                "phone": p["phone"],
                "note": p["note"],
                **calc,
            }
        )

    summary = {
        "parties_count": len(rows_all),
        "entries_count": len(entries),
        "due_parties": sum(1 for r in rows_all if r["balance_due"] > 0),
        "unpaid_only_parties": sum(1 for r in rows_all if r["status"] == "due"),
        "part_paid_parties": sum(1 for r in rows_all if r["status"] == "part_paid"),
        "settled_parties": sum(1 for r in rows_all if r["status"] == "settled"),
        "advance_parties": sum(1 for r in rows_all if r["status"] == "advance"),
        "total_billed": round(sum(r["total_billed"] for r in rows_all), 2),
        "total_paid": round(sum(r["total_paid"] for r in rows_all), 2),
        "total_cash_paid": round(sum(r["total_cash_paid"] for r in rows_all), 2),
        "total_discount": round(sum(r["total_discount"] for r in rows_all), 2),
        "total_due": round(sum(r["balance_due"] for r in rows_all), 2),
        "total_advance": round(sum(r["advance"] for r in rows_all), 2),
    }

    mode_breakdown = sorted(mode_map.values(), key=lambda x: (-x["amount"], x["mode"]))
    monthly_trend = sorted(month_map.values(), key=lambda x: x["month_key"])[-6:]
    top_pending = sorted(
        [
            {
                "id": r["id"],
                "party_name": r["party_name"],
                "balance_due": r["balance_due"],
                "total_billed": r["total_billed"],
                "total_paid": r["total_paid"],
                "status": r["status"],
            }
            for r in rows_all
            if r["balance_due"] > 0.009
        ],
        key=lambda x: (-x["balance_due"], x["party_name"].lower()),
    )[:5]

    q = search.strip().lower()
    filtered = []
    for r in rows_all:
        if q:
            hay = f"{r['party_name']} {r['phone']} {r['note']}".lower()
            if q not in hay:
                continue
        if status == "due_all" and r["balance_due"] <= 0.009:
            continue
        elif status == "due" and r["status"] != "due":
            continue
        elif status == "part_paid" and r["status"] != "part_paid":
            continue
        elif status == "settled" and r["status"] != "settled":
            continue
        elif status == "advance" and r["status"] != "advance":
            continue
        filtered.append(r)

    filtered.sort(key=lambda r: (-r["balance_due"], r["party_name"].lower()))
    return {
        "year": mo or yr or "all",
        "month": mo,
        "summary": summary,
        "mode_breakdown": mode_breakdown,
        "monthly_trend": monthly_trend,
        "top_pending": top_pending,
        "rows": filtered,
    }


def _is_recent_iso(ts_str: str | None, window_sec: int = 15) -> bool:
    if not ts_str:
        return False
    clean = str(ts_str).replace(" IST", "").strip()
    try:
        dt = datetime.strptime(clean, "%Y-%m-%d %H:%M:%S").replace(tzinfo=IST)
        return abs((datetime.now(IST) - dt).total_seconds()) <= window_sec
    except Exception:
        return False


def create_ledger_party(
    party_name: str,
    phone: str = "",
    note: str = "",
    opening_due: float = 0.0,
    opening_date: str = "",
) -> dict[str, Any]:
    ensure_init()
    name = party_name.strip()
    if not name:
        raise ValueError("Party name is required")
    now_str = now_ist_iso()
    clean_phone = (phone or "").strip()
    clean_note = (note or "").strip()

    with get_conn() as db:
        dup = db.fetchone(
            "SELECT * FROM ledger_parties WHERE LOWER(TRIM(party_name)) = LOWER(?) AND TRIM(phone) = ? ORDER BY id DESC LIMIT 1",
            (name, clean_phone),
        )
        if dup:
            if _is_recent_iso(dup.get("created_at"), 15):
                return dup
            raise ValueError("Party with this name & mobile already exists")

        if db._pg:
            party = db.fetchone(
                "INSERT INTO ledger_parties (party_name, phone, note, created_at) "
                "VALUES (?, ?, ?, ?) RETURNING *",
                (name, clean_phone, clean_note, now_str),
            )
        else:
            cur = db.execute(
                "INSERT INTO ledger_parties (party_name, phone, note, created_at) VALUES (?, ?, ?, ?)",
                (name, clean_phone, clean_note, now_str),
            )
            party = db.fetchone("SELECT * FROM ledger_parties WHERE id = ?", (cur.lastrowid,))

        assert party is not None
        if opening_due is not None and float(opening_due) != 0:
            op_amt = float(opening_due)
            if not math.isfinite(op_amt) or op_amt <= 0 or op_amt > 1e10:
                raise ValueError("Opening due must be a valid positive amount")
            od = _validate_iso_date(opening_date or datetime.now(IST).strftime("%Y-%m-%d"))
            db.execute(
                "INSERT INTO ledger_entries "
                "(party_id, username, entry_date, entry_type, amount, payment_mode, note, invoice_id, created_at) "
                "VALUES (?, '', ?, 'due', ?, 'Opening', ?, NULL, ?)",
                (int(party["id"]), od, round(op_amt, 2), "Opening Due", now_str),
            )
    return party


def update_ledger_party(
    party_id: int, party_name: str, phone: str = "", note: str = ""
) -> dict[str, Any] | None:
    ensure_init()
    name = party_name.strip()
    if not name:
        raise ValueError("Party name is required")
    with get_conn() as db:
        existing = db.fetchone("SELECT id FROM ledger_parties WHERE id = ?", (party_id,))
        if not existing:
            return None
        db.execute(
            "UPDATE ledger_parties SET party_name = ?, phone = ?, note = ? WHERE id = ?",
            (name, (phone or "").strip(), (note or "").strip(), party_id),
        )
        return db.fetchone("SELECT * FROM ledger_parties WHERE id = ?", (party_id,))


def delete_ledger_party(party_id: int) -> bool:
    ensure_init()
    with get_conn() as db:
        db.execute("DELETE FROM ledger_entries WHERE party_id = ?", (party_id,))
        cur = db.execute("DELETE FROM ledger_parties WHERE id = ?", (party_id,))
        return cur.rowcount > 0


def get_party_ledger(party_id: int, year: str = "", month: str = "") -> dict[str, Any] | None:
    ensure_init()
    mo = month.strip()[:7]
    yr = year.strip()[:4]
    with get_conn() as db:
        party = db.fetchone(
            "SELECT id, party_name, phone, note, created_at FROM ledger_parties WHERE id = ?",
            (party_id,),
        )
        if not party:
            return None
        entries = _fetch_ledger_entries(db, party_id=party_id, year=yr, month=mo)

    calc = _compute_party_totals(entries)
    items: list[dict[str, Any]] = []
    running = 0.0
    for ent in entries:
        etype = ent["entry_type"]
        amt = round(float(ent["amount"] or 0.0), 2)
        if etype == "due":
            title = "Due / Udhar / Bill"
            debit, credit = amt, 0.0
        elif etype == "discount":
            title = "Discount / Adjustment"
            debit, credit = 0.0, amt
        else:
            title = "Payment / Part-Pay Received"
            debit, credit = 0.0, amt
        running = round(running + debit - credit, 2)
        items.append(
            {
                "id": int(ent["id"]),
                "entry_type": etype,
                "date": ent["entry_date"],
                "title": title,
                "mode": ent.get("payment_mode") or "Cash",
                "note": ent.get("note") or "",
                "amount": amt,
                "debit": debit,
                "credit": credit,
                "running_balance": running,
            }
        )

    return {
        "id": int(party["id"]),
        "party_name": party["party_name"],
        "phone": party["phone"],
        "note": party["note"],
        "year": mo or yr or "all",
        "month": mo,
        "summary": calc,
        "items": items,
    }


def _validate_iso_date(raw_date: str) -> str:
    d = (raw_date or datetime.now(IST).strftime("%Y-%m-%d")).strip()[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        raise ValueError("Invalid date format (use YYYY-MM-DD)")
    return d


def _validate_ledger_entry_inputs(
    entry_date: str, entry_type: str, amount: float, payment_mode: str, note: str
) -> tuple[str, str, float, str, str]:
    etype = entry_type.strip().lower()
    if etype not in ("due", "payment", "discount"):
        raise ValueError("Invalid entry_type (use due, payment, or discount)")
    amt = float(amount)
    if not math.isfinite(amt) or amt <= 0 or amt > 1e10:
        raise ValueError("Amount must be a valid number greater than zero")
    clean_date = _validate_iso_date(entry_date)
    mode = (payment_mode or "Cash").strip() or "Cash"
    clean_note = (note or "").strip()
    return clean_date, etype, round(amt, 2), mode, clean_note


def create_ledger_entry(
    party_id: int,
    entry_date: str,
    entry_type: str,
    amount: float,
    payment_mode: str = "Cash",
    note: str = "",
) -> dict[str, Any]:
    ensure_init()
    clean_date, etype, amt, mode, clean_note = _validate_ledger_entry_inputs(
        entry_date, entry_type, amount, payment_mode, note
    )
    now_str = now_ist_iso()

    with get_conn() as db:
        party = db.fetchone("SELECT id FROM ledger_parties WHERE id = ?", (party_id,))
        if not party:
            raise ValueError("Party not found")
        recent_dup = db.fetchone(
            "SELECT * FROM ledger_entries WHERE party_id = ? AND entry_date = ? AND entry_type = ? "
            "AND amount = ? AND payment_mode = ? AND note = ? ORDER BY id DESC LIMIT 1",
            (party_id, clean_date, etype, amt, mode, clean_note),
        )
        if recent_dup and _is_recent_iso(recent_dup.get("created_at"), 15):
            return recent_dup
        if db._pg:
            row = db.fetchone(
                "INSERT INTO ledger_entries "
                "(party_id, username, entry_date, entry_type, amount, payment_mode, note, invoice_id, created_at) "
                "VALUES (?, '', ?, ?, ?, ?, ?, NULL, ?) RETURNING *",
                (party_id, clean_date, etype, amt, mode, clean_note, now_str),
            )
        else:
            cur = db.execute(
                "INSERT INTO ledger_entries "
                "(party_id, username, entry_date, entry_type, amount, payment_mode, note, invoice_id, created_at) "
                "VALUES (?, '', ?, ?, ?, ?, ?, NULL, ?)",
                (party_id, clean_date, etype, amt, mode, clean_note, now_str),
            )
            row = db.fetchone("SELECT * FROM ledger_entries WHERE id = ?", (cur.lastrowid,))
    assert row is not None
    return row


def update_ledger_entry(
    entry_id: int,
    entry_date: str,
    entry_type: str,
    amount: float,
    payment_mode: str = "Cash",
    note: str = "",
) -> dict[str, Any] | None:
    ensure_init()
    clean_date, etype, amt, mode, clean_note = _validate_ledger_entry_inputs(
        entry_date, entry_type, amount, payment_mode, note
    )

    with get_conn() as db:
        existing = db.fetchone("SELECT id FROM ledger_entries WHERE id = ?", (entry_id,))
        if not existing:
            return None
        db.execute(
            "UPDATE ledger_entries SET entry_date = ?, entry_type = ?, amount = ?, payment_mode = ?, note = ? "
            "WHERE id = ?",
            (clean_date, etype, amt, mode, clean_note, entry_id),
        )
        return db.fetchone("SELECT * FROM ledger_entries WHERE id = ?", (entry_id,))


def delete_ledger_entry(entry_id: int) -> bool:
    ensure_init()
    with get_conn() as db:
        cur = db.execute("DELETE FROM ledger_entries WHERE id = ?", (entry_id,))
        return cur.rowcount > 0


def settle_party_balance(
    party_id: int, year: str = "", month: str = "", payment_mode: str = "Cash", note: str = "Full settlement"
) -> dict[str, Any] | None:
    ledger = get_party_ledger(party_id, year=year, month=month)
    if not ledger:
        return None
    due = float(ledger["summary"]["balance_due"] or 0.0)
    if due <= 0.009:
        return None
    today = datetime.now(IST).strftime("%Y-%m-%d")
    return create_ledger_entry(
        party_id=party_id,
        entry_date=today,
        entry_type="payment",
        amount=due,
        payment_mode=payment_mode,
        note=note,
    )
