"""Jaze Networks REST API client for fetching invoices by date range."""

from __future__ import annotations

import asyncio
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from dotenv import dotenv_values

IST = ZoneInfo("Asia/Kolkata")
ENV_PATH = Path(__file__).resolve().parent / ".env"

DEFAULT_CANDIDATE_ENDPOINTS = [
    "/api/v1/get_all_invoices",
    "/api/v1/get_invoices",
    "/api/v1/invoices",
]

_USER_DETAILS_CACHE: dict[str, dict[str, str]] = {}
_USER_DETAILS_CACHE_TS: float = 0.0


async def get_customer_details(username: str) -> dict[str, str]:
    """Fetch subscriber full name, phone, and address from Jaze /api/v1/get_users (cached 10m)."""
    global _USER_DETAILS_CACHE, _USER_DETAILS_CACHE_TS
    uname = username.strip()
    if _USER_DETAILS_CACHE and (time.time() - _USER_DETAILS_CACHE_TS) < 600:
        if uname in _USER_DETAILS_CACHE:
            return _USER_DETAILS_CACHE[uname]

    cfg = load_jaze_config()
    if not cfg["api_token"] or not cfg["api_key"]:
        return {}

    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(
                f"{cfg['base_url']}/api/v1/get_users",
                auth=(cfg["api_token"], cfg["api_key"]),
            )
            if resp.status_code == 200:
                new_cache: dict[str, dict[str, str]] = {}
                for u in _extract_records(resp.json()):
                    u_name = str(u.get("username") or "").strip()
                    if not u_name:
                        continue
                    full_name = " ".join(
                        p for p in [str(u.get("name") or "").strip(), str(u.get("last_name") or "").strip()] if p
                    )
                    addr_parts = [
                        str(u.get("address_line1") or u.get("address") or "").strip(),
                        str(u.get("address_city") or "").strip(),
                        str(u.get("address_state") or "").strip(),
                        str(u.get("address_pin") or "").strip(),
                    ]
                    address = ", ".join(p for p in addr_parts if p)
                    new_cache[u_name] = {
                        "name": full_name or u_name,
                        "phone": str(u.get("phone") or "").strip(),
                        "address": address,
                    }
                if new_cache:
                    _USER_DETAILS_CACHE = new_cache
                    _USER_DETAILS_CACHE_TS = time.time()
    except (httpx.HTTPError, ValueError):
        pass

    return _USER_DETAILS_CACHE.get(uname, {})


def load_jaze_config() -> dict[str, str]:
    values = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    return {
        "base_url": (values.get("JAZE_BASE_URL") or os.getenv("JAZE_BASE_URL") or "https://live.jazenetworks.com").rstrip("/"),
        "api_token": (values.get("JAZE_API_TOKEN") or os.getenv("JAZE_API_TOKEN") or "").strip(),
        "api_key": (values.get("JAZE_API_KEY") or os.getenv("JAZE_API_KEY") or "").strip(),
        "endpoint": (values.get("JAZE_INVOICES_ENDPOINT") or os.getenv("JAZE_INVOICES_ENDPOINT") or "").strip(),
    }


def _extract_records(payload: Any) -> list[dict[str, Any]]:
    """Extract list of invoice dicts from Jaze response (handles [[{Contact, Invoice}, ...]])."""
    if isinstance(payload, list):
        if payload and isinstance(payload[0], list):
            flat: list[dict[str, Any]] = []
            for sub in payload:
                if isinstance(sub, list):
                    flat.extend(r for r in sub if isinstance(r, dict))
            return flat
        return [r for r in payload if isinstance(r, dict)]
    if isinstance(payload, dict):
        for key in ("data", "invoices", "records", "result", "results", "items"):
            val = payload.get(key)
            if isinstance(val, list):
                return _extract_records(val)
            if isinstance(val, dict):
                nested = _extract_records(val)
                if nested:
                    return nested
    return []


def _normalize_invoice(
    raw: dict[str, Any], user_map: dict[str, str] | None = None
) -> dict[str, Any] | None:
    # Jaze /api/v1/get_all_invoices returns {"Contact": {...}, "Invoice": {...}}
    if "Invoice" in raw and isinstance(raw["Invoice"], dict):
        inv = raw["Invoice"]
        contact = raw.get("Contact") if isinstance(raw.get("Contact"), dict) else {}
        inv_id = inv.get("id") or inv.get("public_number")
        uid = str(contact.get("user_id") or "").strip()
        username = (
            (user_map.get(uid) if user_map and uid else None)
            or contact.get("person_title")
            or contact.get("username")
            or uid
            or contact.get("first_name")
        )
        raw_date = inv.get("create_datetime") or inv.get("create_timestamp") or ""
    else:
        inv_id = (
            raw.get("invoice_id")
            or raw.get("invoice_no")
            or raw.get("invoice_number")
            or raw.get("id")
        )
        username = (
            raw.get("username")
            or raw.get("user_id")
            or raw.get("userid")
            or raw.get("customer_name")
        )
        raw_date = (
            raw.get("invoice_date")
            or raw.get("create_datetime")
            or raw.get("date")
            or raw.get("created_at")
            or datetime.now(IST).strftime("%Y-%m-%d")
        )

    if not inv_id or not username:
        return None

    date_str = str(raw_date).strip()
    if len(date_str) >= 10:
        if date_str[2] in ("-", "/") and date_str[5] in ("-", "/"):
            try:
                dt = datetime.strptime(date_str[:10].replace("/", "-"), "%d-%m-%Y")
                date_str = dt.strftime("%Y-%m-%d")
            except ValueError:
                date_str = date_str[:10]
        else:
            date_str = date_str[:10].replace("/", "-")

    return {
        "jaze_invoice_id": str(inv_id),
        "username": str(username),
        "invoice_date": date_str,
        "raw": raw,
    }


async def test_connection() -> dict[str, Any]:
    cfg = load_jaze_config()
    if not cfg["api_token"] or not cfg["api_key"]:
        return {
            "ok": False,
            "message": "API Token aur API Key .env file me set nahi hain.",
        }

    candidates = [cfg["endpoint"]] if cfg["endpoint"] else DEFAULT_CANDIDATE_ENDPOINTS
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        last_status = None
        last_detail = ""
        for path in candidates:
            url = f"{cfg['base_url']}{path if path.startswith('/') else '/' + path}"
            try:
                resp = await client.get(url, auth=(cfg["api_token"], cfg["api_key"]))
                last_status = resp.status_code
                if resp.status_code == 200:
                    records = _extract_records(resp.json())
                    return {
                        "ok": True,
                        "endpoint": path,
                        "message": f"Connected! ({path}) — {len(records)} total invoices available on Jaze.",
                    }
                if resp.status_code in (401, 403):
                    return {
                        "ok": False,
                        "status": resp.status_code,
                        "message": "Authentication failed (401/403). API Token ya Key check karein.",
                    }
                last_detail = resp.text[:200]
            except httpx.HTTPError as exc:
                last_detail = str(exc)

    return {
        "ok": False,
        "status": last_status,
        "message": f"Connection failed (last status: {last_status}). {last_detail}",
    }


async def fetch_invoices(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
    """Fetch invoices from Jaze API, optionally filtering to [start_date, end_date]."""
    cfg = load_jaze_config()
    if not cfg["api_token"] or not cfg["api_key"]:
        return {
            "ok": False,
            "items": [],
            "message": "JAZE_API_TOKEN aur JAZE_API_KEY .env me configured nahi hain.",
        }

    candidates = [cfg["endpoint"]] if cfg["endpoint"] else DEFAULT_CANDIDATE_ENDPOINTS
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        # Fetch user map and invoices in parallel to cut wait time in half
        async def _get_user_map() -> dict[str, str]:
            umap: dict[str, str] = {}
            try:
                u_resp = await client.get(
                    f"{cfg['base_url']}/api/v1/get_users",
                    auth=(cfg["api_token"], cfg["api_key"]),
                )
                if u_resp.status_code == 200:
                    for u in _extract_records(u_resp.json()):
                        if u.get("id") and u.get("username"):
                            umap[str(u["id"]).strip()] = str(u["username"]).strip()
            except (httpx.HTTPError, ValueError):
                pass
            return umap

        user_map_task = asyncio.create_task(_get_user_map())

        for path in candidates:
            url = f"{cfg['base_url']}{path if path.startswith('/') else '/' + path}"
            try:
                resp = await client.get(
                    url,
                    auth=(cfg["api_token"], cfg["api_key"]),
                    params={"start_date": start_date, "end_date": end_date},
                )
                if resp.status_code in (401, 403):
                    user_map_task.cancel()
                    return {
                        "ok": False,
                        "items": [],
                        "message": "Jaze API Auth failed (401/403). Token/Key verify karein.",
                    }
                if resp.status_code != 200:
                    continue

                user_map = await user_map_task
                data = resp.json()
                raw_records = _extract_records(data)
                normalized = [
                    n for n in (_normalize_invoice(r, user_map) for r in raw_records) if n is not None
                ]
                filtered = [
                    n
                    for n in normalized
                    if (not start_date or n["invoice_date"] >= start_date)
                    and (not end_date or n["invoice_date"] <= end_date)
                ]
                return {
                    "ok": True,
                    "endpoint": path,
                    "items": filtered,
                    "raw_count": len(raw_records),
                    "message": f"Fetched {len(filtered)} invoices from {path}",
                }
            except (httpx.HTTPError, ValueError):
                continue

    return {
        "ok": False,
        "items": [],
        "message": "Jaze invoice endpoint se valid JSON response nahi mila.",
    }
