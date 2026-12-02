"""FastAPI application for Jaze Monthly Invoice Tracker with PIN lock, 2 PM IST sync, analytics, and Excel/PDF export."""

from __future__ import annotations

import calendar
import hashlib
import hmac
import io
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import dotenv_values, load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pydantic import BaseModel

import db
import jaze_client

IST = ZoneInfo("Asia/Kolkata")
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(ENV_PATH)

SESSION_COOKIE = "jaze_app_session"
IS_VERCEL = bool(os.getenv("VERCEL"))


def get_app_pin() -> str:
    values = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    return (values.get("APP_PIN") or os.getenv("APP_PIN") or "1234").strip()


def hash_pin(pin: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt.encode("utf-8"), 200_000).hex()
    return f"pbkdf2_sha256${salt}${dk}"


def verify_pin_hash(pin: str, stored: str) -> bool:
    if stored.startswith("pbkdf2_sha256$"):
        parts = stored.split("$")
        if len(parts) != 3:
            return False
        _, salt, expected_hex = parts
        dk = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt.encode("utf-8"), 200_000).hex()
        return hmac.compare_digest(dk, expected_hex)
    return hmac.compare_digest(pin, stored)


def check_app_pin(pin: str) -> bool:
    candidate = pin.strip()
    db_hash = db.get_setting("app_pin_hash", "")
    if db_hash:
        return verify_pin_hash(candidate, db_hash)
    values = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    env_hash = (values.get("APP_PIN_HASH") or os.getenv("APP_PIN_HASH") or "").strip()
    if env_hash:
        return verify_pin_hash(candidate, env_hash)
    return hmac.compare_digest(candidate, get_app_pin())


def _session_secret() -> bytes:
    key = os.getenv("SESSION_SECRET") or os.getenv("JAZE_API_KEY") or get_app_pin()
    return hashlib.sha256(key.encode("utf-8")).digest()


def _sign_session(exp_ts: int) -> str:
    payload = str(exp_ts)
    sig = hmac.new(_session_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def _verify_session(token: str | None) -> bool:
    if not token or "." not in token:
        return False
    payload, sig = token.split(".", 1)
    try:
        exp_ts = int(payload)
    except ValueError:
        return False
    if exp_ts < int(time.time()):
        return False
    expected = hmac.new(_session_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


def require_auth(request: Request) -> None:
    if not _verify_session(request.cookies.get(SESSION_COOKIE)):
        raise HTTPException(status_code=401, detail="PIN required")


async def run_sync_range(
    start_date: str | None = None, end_date: str | None = None, trigger: str = "manual"
) -> dict[str, Any]:
    if not start_date and not end_date:
        today = datetime.now(IST).strftime("%Y-%m-%d")
        latest = db.get_latest_invoice_date()
        start_date = latest if latest else f"{today[:4]}-01-01"
        end_date = today
    res = await jaze_client.fetch_invoices(start_date, end_date)
    now_str = db.now_ist_iso()
    db.set_setting("last_sync_at", now_str)
    db.set_setting("last_sync_trigger", trigger)

    if not res["ok"]:
        db.set_setting("last_sync_status", "error")
        db.set_setting("last_sync_message", res["message"])
        return {**res, "inserted": 0, "skipped": 0, "synced_at": now_str}

    inserted, skipped = db.upsert_invoices(res["items"])
    msg = f"{res['message']} — {inserted} added, {skipped} already present."
    db.set_setting("last_sync_status", "ok")
    db.set_setting("last_sync_message", msg)
    return {
        "ok": True,
        "inserted": inserted,
        "skipped": skipped,
        "message": msg,
        "synced_at": now_str,
    }


def scheduled_daily_sync() -> None:
    """Runs daily at 2:00 PM IST (14:00 Asia/Kolkata)."""
    import asyncio

    today = datetime.now(IST).strftime("%Y-%m-%d")
    asyncio.run(run_sync_range(today, today, trigger="scheduled_2pm_ist"))


scheduler = BackgroundScheduler(timezone=IST)


@asynccontextmanager
async def lifespan(_: FastAPI):
    import threading

    db.init_db()
    if not IS_VERCEL:
        sync_hour = int(os.getenv("SYNC_HOUR_IST", "14"))
        sync_minute = int(os.getenv("SYNC_MINUTE_IST", "0"))
        scheduler.add_job(
            scheduled_daily_sync,
            trigger="cron",
            hour=sync_hour,
            minute=sync_minute,
            id="daily_jaze_sync",
            replace_existing=True,
        )
        scheduler.start()
        threading.Thread(target=scheduled_daily_sync, daemon=True).start()
    try:
        yield
    finally:
        if not IS_VERCEL and scheduler.running:
            scheduler.shutdown(wait=False)


app = FastAPI(title="Jaze Monthly Invoice Tracker", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


# --- Pydantic Models ---
class PinLoginRequest(BaseModel):
    pin: str


class RateUpdateRequest(BaseModel):
    custom_rate: float | None
    apply_to_all_months: bool = False
    scope: str = "default"


class PaidUpdateRequest(BaseModel):
    is_paid: bool


class BulkPaidRequest(BaseModel):
    ids: list[int]
    is_paid: bool


class SyncRequest(BaseModel):
    month: str | None = None  # YYYY-MM for fetching an entire old/current month
    start_date: str | None = None
    end_date: str | None = None


class ManualInvoiceRequest(BaseModel):
    jaze_invoice_id: str | None = None
    username: str
    invoice_date: str
    custom_rate: float | None = None


class DefaultRateRequest(BaseModel):
    default_rate: float | None
    backfill_empty: bool = True


class EnvConfigRequest(BaseModel):
    api_token: str
    api_key: str
    endpoint: str = ""
    new_pin: str = ""


class YearCleanupRequest(BaseModel):
    year: str


class BillToRequest(BaseModel):
    bill_name: str = ""
    bill_address: str = ""
    bill_phone: str = ""


# --- Auth Endpoints ---
@app.get("/api/auth/status")
def auth_status(request: Request) -> dict[str, Any]:
    return {"authenticated": _verify_session(request.cookies.get(SESSION_COOKIE))}


@app.post("/api/auth/login")
def auth_login(body: PinLoginRequest, response: Response) -> dict[str, Any]:
    if not check_app_pin(body.pin):
        raise HTTPException(status_code=401, detail="Invalid PIN. Please try again.")
    ttl = 60 * 60 * 24 * 7
    token = _sign_session(int(time.time()) + ttl)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        secure=IS_VERCEL,
        max_age=ttl,
    )
    return {"ok": True}


@app.post("/api/auth/logout")
def auth_logout(response: Response) -> dict[str, Any]:
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


# --- App Pages ---
@app.get("/")
def serve_home() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "time_ist": db.now_ist_iso(), "db": "postgres" if db.is_postgres() else "sqlite"}


@app.get("/api/cron/sync")
async def vercel_cron_sync(request: Request) -> dict[str, Any]:
    cron_secret = (os.getenv("CRON_SECRET") or "").strip()
    if cron_secret:
        auth_hdr = request.headers.get("authorization", "")
        if auth_hdr != f"Bearer {cron_secret}":
            raise HTTPException(status_code=401, detail="Invalid cron secret")
    today = datetime.now(IST).strftime("%Y-%m-%d")
    return await run_sync_range(today, today, trigger="vercel_cron_2pm_ist")


# --- Protected Invoice & Sync Endpoints ---
def get_bill_profile() -> dict[str, str]:
    values = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    def _v(key: str, default: str = "") -> str:
        return (values.get(key) or os.getenv(key) or default).strip()
    return {
        "company": _v("BILL_COMPANY", "SPOTNET SERVICES"),
        "mobile": _v("BILL_MOBILE"),
        "address": _v("BILL_ADDRESS"),
        "gstin": _v("BILL_GSTIN"),
        "bank_ac": _v("BILL_BANK_AC"),
        "bank_ifsc": _v("BILL_BANK_IFSC"),
        "bank_name": _v("BILL_BANK_NAME"),
        "upi": _v("BILL_UPI"),
    }


@app.get("/api/invoices", dependencies=[Depends(require_auth)])
def list_invoices(
    month: str = "",
    search: str = "",
    status: str = "all",
    date_range: str = "month",
    sort: str = "asc",
    page: int = 1,
    page_size: int = 10,
    include_analytics: bool = True,
) -> dict[str, Any]:
    target_month = month or datetime.now(IST).strftime("%Y-%m")
    res = db.get_invoices_page(
        month_key=target_month,
        search=search,
        status=status,
        date_range=date_range,
        sort=sort,
        page=page,
        page_size=page_size,
        include_analytics=include_analytics,
    )
    if include_analytics:
        res["bill_profile"] = get_bill_profile()
    return res


@app.get("/api/analytics", dependencies=[Depends(require_auth)])
def get_analytics_only(month: str = "") -> dict[str, Any]:
    target_month = month or datetime.now(IST).strftime("%Y-%m")
    return db.get_analytics(target_month)


@app.post("/api/invoices/sync", dependencies=[Depends(require_auth)])
async def sync_invoices(body: SyncRequest) -> dict[str, Any]:
    if body.month:
        try:
            year, mon = map(int, body.month.split("-"))
            last_day = calendar.monthrange(year, mon)[1]
            start_date = f"{year:04d}-{mon:02d}-01"
            end_date = f"{year:04d}-{mon:02d}-{last_day:02d}"
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid month format (use YYYY-MM)") from exc
        return await run_sync_range(start_date, end_date, trigger=f"fetch_month:{body.month}")

    return await run_sync_range(body.start_date, body.end_date, trigger="incremental_sync")


@app.get("/api/invoices/year", dependencies=[Depends(require_auth)])
def list_year_invoices(year: str = "") -> dict[str, Any]:
    target_year = year or datetime.now(IST).strftime("%Y")
    rows = db.get_year_invoices(target_year)
    return {"year": target_year, "rows": rows}


@app.post("/api/admin/year-cleanup", dependencies=[Depends(require_auth)])
def year_cleanup(body: YearCleanupRequest) -> dict[str, Any]:
    deleted = db.cleanup_year_invoices(body.year.strip())
    return {"ok": True, "year": body.year.strip(), "deleted": deleted}


@app.post("/api/invoices/manual", dependencies=[Depends(require_auth)])
def add_manual_invoice(body: ManualInvoiceRequest) -> dict[str, Any]:
    inv_id = body.jaze_invoice_id or f"MAN-{body.username}-{body.invoice_date}-{secrets.token_hex(2)}"
    inserted, skipped = db.upsert_invoices(
        [
            {
                "jaze_invoice_id": inv_id,
                "username": body.username,
                "invoice_date": body.invoice_date,
                "raw": {"source": "manual"},
            }
        ]
    )
    if inserted and body.custom_rate is not None:
        inv_pk = db.get_invoice_id_by_jaze_id(inv_id)
        if inv_pk is not None:
            db.update_custom_rate(inv_pk, body.custom_rate, apply_to_all_months=False)
    return {"ok": True, "inserted": inserted, "skipped": skipped}


@app.patch("/api/invoices/{invoice_id}/rate", dependencies=[Depends(require_auth)])
def patch_rate(invoice_id: int, body: RateUpdateRequest) -> dict[str, Any]:
    updated = db.update_custom_rate(
        invoice_id,
        body.custom_rate,
        apply_to_all_months=body.apply_to_all_months,
        scope=body.scope,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return {"ok": True, "invoice": updated}


@app.patch("/api/invoices/{invoice_id}/paid", dependencies=[Depends(require_auth)])
def patch_paid(invoice_id: int, body: PaidUpdateRequest) -> dict[str, Any]:
    updated = db.set_paid_status(invoice_id, body.is_paid)
    if not updated:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return {"ok": True, "invoice": updated}


@app.post("/api/invoices/bulk-paid", dependencies=[Depends(require_auth)])
def bulk_paid(body: BulkPaidRequest) -> dict[str, Any]:
    count = db.set_bulk_paid_status(body.ids, body.is_paid)
    return {"ok": True, "updated": count}


@app.get("/api/invoices/{invoice_id}/bill-data", dependencies=[Depends(require_auth)])
async def get_bill_data(invoice_id: int) -> dict[str, Any]:
    inv = db.get_invoice_by_id(invoice_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    customer = await jaze_client.get_customer_details(inv["username"])
    return {"invoice": inv, "customer": customer}


@app.put("/api/customers/{username}/bill-to", dependencies=[Depends(require_auth)])
def save_bill_to(username: str, body: BillToRequest) -> dict[str, Any]:
    profile = db.upsert_customer_profile(
        username, body.bill_name, body.bill_address, body.bill_phone
    )
    return {"ok": True, "profile": profile}


@app.delete("/api/invoices/{invoice_id}", dependencies=[Depends(require_auth)])
def remove_invoice(invoice_id: int) -> dict[str, Any]:
    if not db.delete_invoice(invoice_id):
        raise HTTPException(status_code=404, detail="Invoice not found")
    return {"ok": True}


@app.post("/api/settings/default-rate", dependencies=[Depends(require_auth)])
def update_default_rate(body: DefaultRateRequest) -> dict[str, Any]:
    updated_count = db.set_default_rate(body.default_rate, backfill_empty=body.backfill_empty)
    return {"ok": True, "backfilled_rows": updated_count}


@app.get("/api/test-jaze", dependencies=[Depends(require_auth)])
async def test_jaze() -> dict[str, Any]:
    return await jaze_client.test_connection()


@app.post("/api/settings/env", dependencies=[Depends(require_auth)])
def save_env_settings(body: EnvConfigRequest) -> dict[str, Any]:
    new_pin = body.new_pin.strip()
    if not new_pin:
        return {"ok": False, "message": "Please enter a new PIN."}

    pin_hash = hash_pin(new_pin)
    db.set_setting("app_pin_hash", pin_hash)

    if IS_VERCEL:
        return {
            "ok": True,
            "message": "New PIN saved securely as a hash.",
        }

    if ENV_PATH.exists():
        existing = dotenv_values(ENV_PATH)
        existing_dict = {k: (v or "") for k, v in existing.items() if k != "APP_PIN"}
        existing_dict["APP_PIN_HASH"] = pin_hash
        lines = [f"{k}={v}" for k, v in existing_dict.items()]
        ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"ok": True, "message": "New PIN saved securely as a hash in .env and DB!"}


@app.get("/api/export/excel", dependencies=[Depends(require_auth)])
def export_excel(month: str = "", year: str = "") -> Response:
    if year:
        label = year
        rows = db.get_year_invoices(year)
        total_amt = sum(float(r["custom_rate"] or 0) for r in rows)
        paid_cnt = sum(1 for r in rows if r["is_paid"])
        unpaid_cnt = len(rows) - paid_cnt
        total_cnt = len(rows)
    else:
        target_month = month or datetime.now(IST).strftime("%Y-%m")
        label = target_month
        rows = db.get_monthly_invoices(target_month)
        analytics = db.get_analytics(target_month)
        total_amt = analytics["total_amount"]
        paid_cnt = analytics["paid_count"]
        unpaid_cnt = analytics["unpaid_count"]
        total_cnt = analytics["total_count"]

    wb = Workbook()
    ws = wb.active
    ws.title = f"Invoices_{label}"

    headers = ["Sr. No.", "Bill No.", "Username", "Invoice / RC Date", "Rate / Price (INR)", "Status"]
    ws.append(headers)

    header_fill = PatternFill(start_color="EA580C", end_color="EA580C", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    paid_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    paid_font = Font(bold=True, color="15803D")
    unpaid_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    unpaid_font = Font(bold=True, color="DC2626")

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for idx, row in enumerate(rows, start=1):
        is_paid = bool(row["is_paid"])
        ws.append(
            [
                idx,
                str(row.get("bill_no") or ""),
                str(row["username"]),
                str(row["invoice_date"]),
                float(row["custom_rate"]) if row["custom_rate"] is not None else "",
                "Paid" if is_paid else "Unpaid",
            ]
        )
        excel_row = idx + 1
        row_fill = paid_fill if is_paid else unpaid_fill
        status_font = paid_font if is_paid else unpaid_font
        for c in range(1, 7):
            cell = ws.cell(row=excel_row, column=c)
            cell.fill = row_fill
            if c == 6:
                cell.font = status_font

    ws.append([])
    ws.append([
        "",
        "",
        "Total",
        int(total_cnt),
        float(total_amt),
        f"Paid: {paid_cnt} | Unpaid: {unpaid_cnt}",
    ])

    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = max(max_len + 4, 14)

    buf = io.BytesIO()
    wb.save(buf)
    data = buf.getvalue()
    filename = f"SpotNet_Invoices_{label}.xlsx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(data)),
        },
    )


# --- Customer Ledger Endpoints ---

class LedgerEntryRequest(BaseModel):
    username: str
    entry_date: str
    entry_type: str = "payment"  # payment | charge | discount
    amount: float
    payment_mode: str = "Cash"
    note: str = ""
    invoice_id: int | None = None


class LedgerEntryUpdateRequest(BaseModel):
    entry_date: str
    entry_type: str = "payment"
    amount: float
    payment_mode: str = "Cash"
    note: str = ""
    invoice_id: int | None = None


@app.get("/api/ledger", dependencies=[Depends(require_auth)])
def get_ledger(year: str = "", search: str = "", status: str = "all") -> dict[str, Any]:
    return db.get_ledger_overview(year=year, search=search, status=status)


@app.get("/api/ledger/{username}", dependencies=[Depends(require_auth)])
def get_customer_ledger(username: str, year: str = "") -> dict[str, Any]:
    return db.get_customer_ledger(username=username, year=year)


@app.post("/api/ledger/entries", dependencies=[Depends(require_auth)])
def add_ledger_entry(body: LedgerEntryRequest) -> dict[str, Any]:
    try:
        entry = db.create_ledger_entry(
            username=body.username,
            entry_date=body.entry_date,
            entry_type=body.entry_type,
            amount=body.amount,
            payment_mode=body.payment_mode,
            note=body.note,
            invoice_id=body.invoice_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "entry": entry}


@app.put("/api/ledger/entries/{entry_id}", dependencies=[Depends(require_auth)])
def edit_ledger_entry(entry_id: int, body: LedgerEntryUpdateRequest) -> dict[str, Any]:
    try:
        updated = db.update_ledger_entry(
            entry_id=entry_id,
            entry_date=body.entry_date,
            entry_type=body.entry_type,
            amount=body.amount,
            payment_mode=body.payment_mode,
            note=body.note,
            invoice_id=body.invoice_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Ledger entry not found")
    return {"ok": True, "entry": updated}


@app.delete("/api/ledger/entries/{entry_id}", dependencies=[Depends(require_auth)])
def remove_ledger_entry(entry_id: int) -> dict[str, Any]:
    if not db.delete_ledger_entry(entry_id):
        raise HTTPException(status_code=404, detail="Ledger entry not found")
    return {"ok": True}


@app.post("/api/ledger/{username}/mark-all-paid", dependencies=[Depends(require_auth)])
def mark_customer_all_paid(username: str, year: str = "") -> dict[str, Any]:
    count = db.mark_customer_invoices_paid(username=username, year=year)
    return {"ok": True, "updated": count}


@app.get("/api/export/ledger-excel", dependencies=[Depends(require_auth)])
def export_ledger_excel(year: str = "", search: str = "", status: str = "all") -> Response:
    data_res = db.get_ledger_overview(year=year, search=search, status=status)
    rows = data_res["rows"]
    summary = data_res["summary"]
    label = data_res["year"]

    wb = Workbook()
    ws = wb.active
    ws.title = f"Ledger_{label}"
    headers = ["Sr. No.", "Customer Name", "Username", "Phone", "Bills (Paid/Total)", "Total Billed (INR)", "Total Paid (INR)", "Balance Due (INR)", "Advance (INR)", "Status"]
    ws.append(headers)

    header_fill = PatternFill(start_color="EA580C", end_color="EA580C", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    status_labels = {"settled": "Paid", "part_paid": "Part Paid", "due": "Unpaid / Due", "advance": "Advance"}
    paid_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    part_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    due_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    adv_fill = PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid")

    for idx, r in enumerate(rows, start=1):
        st = r["status"]
        ws.append([
            idx,
            r["bill_name"] or r["username"],
            r["username"],
            r["bill_phone"] or "",
            f"{r['paid_bills']}/{r['total_bills']}",
            float(r["total_billed"]),
            float(r["total_paid"]),
            float(r["balance_due"]),
            float(r["advance"]),
            status_labels.get(st, st),
        ])
        fill = paid_fill if st == "settled" else part_fill if st == "part_paid" else adv_fill if st == "advance" else due_fill
        for c in range(1, 11):
            ws.cell(row=idx + 1, column=c).fill = fill

    ws.append([])
    ws.append([
        "",
        "TOTAL",
        f"{len(rows)} customers",
        "",
        "",
        float(sum(r["total_billed"] for r in rows)),
        float(sum(r["total_paid"] for r in rows)),
        float(sum(r["balance_due"] for r in rows)),
        float(sum(r["advance"] for r in rows)),
        f"Summary Due: {summary['total_due']}",
    ])

    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = max(max_len + 4, 14)

    buf = io.BytesIO()
    wb.save(buf)
    raw = buf.getvalue()
    filename = f"SpotNet_Ledger_{label}.xlsx"
    return Response(
        content=raw,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(raw)),
        },
    )


if __name__ == "__main__":
    import sys
    import uvicorn

    if sys.stdout is None or sys.stderr is None:
        log_file = open(BASE_DIR / "app.log", "a", encoding="utf-8")
        if sys.stdout is None:
            sys.stdout = log_file
        if sys.stderr is None:
            sys.stderr = log_file

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("app:app", host="127.0.0.1", port=port, reload=False, use_colors=False)
