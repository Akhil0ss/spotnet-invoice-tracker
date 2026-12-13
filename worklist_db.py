"""Independent Worklist persistence; never changes invoice or ledger tables."""
from __future__ import annotations

import hashlib
import json
import threading
from contextlib import contextmanager
from datetime import datetime
from uuid import uuid4

import db

_SCHEMA_LOCK = threading.Lock()
_SCHEMA_TARGET: str | None = None
CLOSED = ("completed", "rejected", "cancelled")
FIELDS = ("title", "description", "customer", "phone", "location", "category", "status",
          "priority", "progress", "assigned_to", "received_on", "due_date", "reason", "rejected_by")


class WorklistError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


@contextmanager
def transaction():
    with db.get_conn() as conn:
        if conn._pg:
            with conn._conn.transaction():
                yield conn
        else:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA busy_timeout = 10000")
            conn.execute("BEGIN IMMEDIATE")
            yield conn


def ensure_schema():
    global _SCHEMA_TARGET
    target = db._database_url() if db.is_postgres() else str(db.DB_PATH)
    if _SCHEMA_TARGET == target:
        return
    with _SCHEMA_LOCK:
        if _SCHEMA_TARGET == target:
            return
        with transaction() as conn:
            # Serialize first-start DDL across PostgreSQL workers/serverless instances.
            if conn._pg:
                conn.execute("SELECT pg_advisory_xact_lock(837620491)")
            conn.execute("""CREATE TABLE IF NOT EXISTS worklist_items (
                id TEXT PRIMARY KEY, create_hash TEXT NOT NULL,
                title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
                customer TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '',
                location TEXT NOT NULL DEFAULT '', category TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('received','accepted','in_progress','on_hold','completed','rejected','cancelled')),
                priority TEXT NOT NULL CHECK(priority IN ('low','normal','high')),
                progress INTEGER NOT NULL CHECK(progress BETWEEN 0 AND 100),
                assigned_to TEXT NOT NULL DEFAULT '', received_on TEXT NOT NULL,
                due_date TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
                rejected_by TEXT NOT NULL DEFAULT '', completed_at TEXT NOT NULL DEFAULT '',
                archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS worklist_checklist (
                id TEXT PRIMARY KEY, work_id TEXT NOT NULL REFERENCES worklist_items(id),
                title TEXT NOT NULL, done INTEGER NOT NULL CHECK(done IN (0,1)), position INTEGER NOT NULL
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS worklist_history (
                id TEXT PRIMARY KEY, work_id TEXT NOT NULL REFERENCES worklist_items(id),
                version INTEGER NOT NULL, event TEXT NOT NULL, changes TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
                UNIQUE(work_id, version)
            )""")
            if conn._pg:
                # Supabase exposes public-schema tables through its Data API.
                # Keep these private to the backend connection that owns them.
                for table in ("worklist_items", "worklist_checklist", "worklist_history"):
                    conn.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            for name, table, cols in (
                ("wl_status", "worklist_items", "archived,status,due_date"),
                ("wl_updated", "worklist_items", "archived,updated_at,id"),
                ("wl_checklist", "worklist_checklist", "work_id,position"),
                ("wl_history", "worklist_history", "work_id,version"),
            ):
                conn.execute(f"CREATE INDEX IF NOT EXISTS {name} ON {table}({cols})")
        _SCHEMA_TARGET = target


def _item(conn, work_id: str):
    row = conn.fetchone("SELECT * FROM worklist_items WHERE id = ?", (work_id,))
    if not row:
        raise WorklistError(404, "Work item not found")
    return row


def _checklist(conn, work_id):
    rows = conn.fetchall("SELECT id,title,done FROM worklist_checklist WHERE work_id = ? ORDER BY position", (work_id,))
    for r in rows:
        r["done"] = bool(r["done"])
    return rows


def _public(row):
    row = dict(row)
    row.pop("create_hash", None)
    row["archived"] = bool(row["archived"])
    row["overdue"] = bool(row["due_date"] and row["due_date"] < datetime.now(db.IST).date().isoformat()
                          and row["status"] not in CLOSED and not row["archived"])
    return row


def _detail(conn, work_id):
    row = _public(_item(conn, work_id))
    row["checklist"] = _checklist(conn, work_id)
    row["history"] = conn.fetchall(
        "SELECT event,changes,note,created_at,version FROM worklist_history WHERE work_id = ? ORDER BY version DESC LIMIT 100",
        (work_id,))
    for event in row["history"]:
        event["changes"] = json.loads(event["changes"])
    return row


def detail(work_id):
    ensure_schema()
    with db.get_conn() as conn:
        return _detail(conn, work_id)


def _history(conn, work_id, version, event, changes, note, now):
    conn.execute("INSERT INTO worklist_history (id,work_id,version,event,changes,note,created_at) VALUES (?,?,?,?,?,?,?)",
                 (str(uuid4()), work_id, version, event, json.dumps(changes, ensure_ascii=False), note, now))


def _save_checklist(conn, work_id, checklist):
    conn.execute("DELETE FROM worklist_checklist WHERE work_id = ?", (work_id,))
    for pos, entry in enumerate(checklist):
        conn.execute("INSERT INTO worklist_checklist (id,work_id,title,done,position) VALUES (?,?,?,?,?)",
                     (entry["id"], work_id, entry["title"], int(entry["done"]), pos))


def _normalize(data):
    values = {k: data[k] for k in FIELDS}
    if values["status"] == "completed":
        values["progress"] = 100
    elif values["progress"] == 100:
        raise WorklistError(422, "Set status to Completed for 100% progress")
    if values["status"] == "completed" and any(not c["done"] for c in data["checklist"]):
        raise WorklistError(422, "Finish the checklist before marking this work completed")
    return values


def create(data):
    ensure_schema()
    values = _normalize(data)
    work_id = data["request_id"]
    fingerprint = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    now = datetime.now(db.IST).isoformat(timespec="seconds")
    with transaction() as conn:
        if conn._pg:
            # Retry-safe creation even when two workers receive the same submission.
            lock_key = int(hashlib.sha256(work_id.encode()).hexdigest()[:15], 16)
            conn.execute("SELECT pg_advisory_xact_lock(?)", (lock_key,))
        existing = conn.fetchone("SELECT id,create_hash FROM worklist_items WHERE id = ?", (work_id,))
        if existing:
            if existing["create_hash"] != fingerprint:
                raise WorklistError(409, "This submission was already saved. Refresh before adding another work item.")
            return _detail(conn, work_id)
        cols = ("id", "create_hash", *FIELDS, "completed_at", "created_at", "updated_at")
        params = [work_id, fingerprint, *(values[k] for k in FIELDS), now if values["status"] == "completed" else "", now, now]
        conn.execute(f"INSERT INTO worklist_items ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", params)
        _save_checklist(conn, work_id, data["checklist"])
        _history(conn, work_id, 1, "created", {"status": {"from": "", "to": values["status"]}}, data["note"], now)
        return _detail(conn, work_id)


def update(work_id, data):
    ensure_schema()
    values = _normalize(data)
    now = datetime.now(db.IST).isoformat(timespec="seconds")
    with transaction() as conn:
        row = _item(conn, work_id)
        if row["version"] != data["version"]:
            raise WorklistError(409, "This work changed on another device. Reload it before saving.")
        if row["archived"]:
            raise WorklistError(409, "Restore archived work before editing it")
        previous = _checklist(conn, work_id)
        allowed_ids = {c["id"] for c in previous}
        for c in data["checklist"]:
            # A checklist ID belongs to exactly one work item.
            if c["id"] not in allowed_ids and conn.fetchone("SELECT id FROM worklist_checklist WHERE id = ?", (c["id"],)):
                raise WorklistError(422, "Invalid checklist item")
        changes = {k: {"from": row[k], "to": v} for k, v in values.items() if row[k] != v}
        if previous != data["checklist"]:
            changes["checklist"] = {"from": previous, "to": data["checklist"]}
        if not changes and not data["note"]:
            return _detail(conn, work_id)
        completed = (row["completed_at"] or now) if values["status"] == "completed" else ""
        cur = conn.execute(f"UPDATE worklist_items SET {','.join(k+' = ?' for k in FIELDS)}, completed_at = ?, updated_at = ?, version = version + 1 WHERE id = ? AND version = ?",
                           [*(values[k] for k in FIELDS), completed, now, work_id, data["version"]])
        if cur.rowcount != 1:
            raise WorklistError(409, "This work changed on another device. Reload it before saving.")
        if "checklist" in changes:
            _save_checklist(conn, work_id, data["checklist"])
        event = "reopened" if row["status"] in CLOSED and values["status"] not in CLOSED else "updated"
        _history(conn, work_id, row["version"] + 1, event, changes, data["note"], now)
        return _detail(conn, work_id)


def archive(work_id, version, archived):
    ensure_schema()
    with transaction() as conn:
        row = _item(conn, work_id)
        if row["version"] != version:
            raise WorklistError(409, "This work changed on another device. Reload it before saving.")
        if bool(row["archived"]) == archived:
            return _detail(conn, work_id)
        now = datetime.now(db.IST).isoformat(timespec="seconds")
        cur = conn.execute("UPDATE worklist_items SET archived = ?, version = version + 1, updated_at = ? WHERE id = ? AND version = ?",
                           (int(archived), now, work_id, version))
        if cur.rowcount != 1:
            raise WorklistError(409, "This work changed on another device. Reload it before saving.")
        _history(conn, work_id, version + 1, "archived" if archived else "restored", {}, "", now)
        return _detail(conn, work_id)


def delete(work_id, version):
    ensure_schema()
    with transaction() as conn:
        row = _item(conn, work_id)
        if row["version"] != version:
            raise WorklistError(409, "This work changed on another device. Reload it before deleting.")
        if not row["archived"]:
            raise WorklistError(409, "Archive work before deleting it permanently.")
        conn.execute("DELETE FROM worklist_checklist WHERE work_id = ?", (work_id,))
        conn.execute("DELETE FROM worklist_history WHERE work_id = ?", (work_id,))
        cur = conn.execute("DELETE FROM worklist_items WHERE id = ? AND version = ?", (work_id, version))
        if cur.rowcount != 1:
            raise WorklistError(409, "This work changed on another device. Reload it before deleting.")
        return {"deleted": True, "id": work_id}


def listing(*, q="", status="", category="", priority="", assigned_to="", date_from="", date_to="", archived=False, overdue=False, page=1, page_size=10):
    ensure_schema()
    today = datetime.now(db.IST).date().isoformat()
    where, params = ["archived = ?"], [int(archived)]
    if q:
        # Literal substring search: '%' and '_' in a customer name aren't SQL wildcards.
        escaped = q.lower().replace("!", "!!").replace("%", "!%").replace("_", "!_")
        where.append("(" + " OR ".join(f"LOWER({col}) LIKE ? ESCAPE '!'" for col in ("title", "customer", "phone", "location", "assigned_to")) + ")")
        params.extend([f"%{escaped}%"] * 5)
    for key, value in (("status", status), ("category", category), ("priority", priority), ("assigned_to", assigned_to)):
        if value:
            where.append(f"{key} = ?")
            params.append(value)
    for op, value in ((">=", date_from), ("<=", date_to)):
        if value:
            where.append(f"received_on {op} ?")
            params.append(value)
    due = "due_date <> '' AND due_date < ? AND status NOT IN ('completed','rejected','cancelled')"
    if overdue:
        where.append(due)
        params.append(today)
    clause = " AND ".join(where)
    with db.get_conn() as conn:
        total = conn.fetchone(f"SELECT COUNT(*) AS n FROM worklist_items WHERE {clause}", params)["n"]
        page = min(page, max(1, (total + page_size - 1) // page_size))
        rows = conn.fetchall(f"""SELECT * FROM worklist_items WHERE {clause}
            ORDER BY CASE WHEN status IN ('completed','rejected','cancelled') THEN 1 ELSE 0 END,
            CASE WHEN due_date <> '' AND due_date < ? THEN 0 ELSE 1 END,
            CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
            updated_at DESC, id DESC LIMIT ? OFFSET ?""", [*params, today, page_size, (page - 1) * page_size])
        # Overview always covers the selected active/archive collection, independent of filters.
        stats = {r["status"]: r["n"] for r in conn.fetchall("SELECT status,COUNT(*) AS n FROM worklist_items WHERE archived = ? GROUP BY status", (int(archived),))}
        stats["total"] = sum(stats.values())
        stats["overdue"] = conn.fetchone(f"SELECT COUNT(*) AS n FROM worklist_items WHERE archived = ? AND {due}", (int(archived), today))["n"]
        assignees = [r["assigned_to"] for r in conn.fetchall("SELECT DISTINCT assigned_to FROM worklist_items WHERE assigned_to <> '' ORDER BY assigned_to")]
        return {"items": [_public(r) for r in rows], "total": total, "page": page, "page_size": page_size,
                "pages": max(1, (total + page_size - 1) // page_size), "stats": stats, "assignees": assignees}
