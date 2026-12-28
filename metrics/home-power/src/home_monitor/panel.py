from __future__ import annotations

import time
from typing import Any

from home_monitor.mapping import METRIC, forecast_from_days


def _num(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def latest_by_key(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        ident = str(row.get(key) or "")
        if not ident:
            continue
        prev = out.get(ident)
        if prev is None or int(row.get("__time__") or 0) >= int(prev.get("__time__") or 0):
            # Prefer later ingested_at when __time__ ties.
            if prev and int(row.get("__time__") or 0) == int(prev.get("__time__") or 0):
                if int(row.get("ingested_at") or 0) < int(prev.get("ingested_at") or 0):
                    continue
            out[ident] = row
    return out


def build_panel(log_store: Any, now: int | None = None) -> dict[str, Any]:
    now = now or int(time.time())
    day = 24 * 3600
    fetch_rows = log_store.query(
        f"metric: {METRIC} and event_type: fetch_log and stage: done", now - 7 * day, now + 60, limit=20
    )
    fetch_rows = sorted(fetch_rows, key=lambda row: int(row.get("__time__") or 0), reverse=True)
    latest_fetch = fetch_rows[0] if fetch_rows else None
    stale = True
    if latest_fetch:
        stale = now - int(latest_fetch.get("__time__") or 0) > 26 * 3600

    balances = latest_by_key(
        log_store.query(f"metric: {METRIC} and event_type: balance", now - 14 * day, now + 60, limit=100),
        "household_id",
    )
    daily_rows = log_store.query(f"metric: {METRIC} and event_type: daily_usage", now - 40 * day, now + day, limit=400)
    monthly_rows = log_store.query(
        f"metric: {METRIC} and event_type: monthly_bill", now - 400 * day, now + day, limit=200
    )

    daily_latest: dict[tuple[str, str], dict[str, Any]] = {}
    for row in daily_rows:
        key = (str(row.get("household_id") or ""), str(row.get("usage_date") or ""))
        prev = daily_latest.get(key)
        if prev is None or int(row.get("ingested_at") or 0) >= int(prev.get("ingested_at") or 0):
            daily_latest[key] = row

    monthly_latest: dict[tuple[str, str], dict[str, Any]] = {}
    for row in monthly_rows:
        key = (str(row.get("household_id") or ""), str(row.get("bill_month") or ""))
        prev = monthly_latest.get(key)
        if prev is None or int(row.get("ingested_at") or 0) >= int(prev.get("ingested_at") or 0):
            monthly_latest[key] = row

    household_ids = sorted(set(balances) | {hid for hid, _ in daily_latest})
    households = []
    for hid in household_ids:
        balance = balances.get(hid) or {}
        days = [
            row
            for (household_id, _), row in daily_latest.items()
            if household_id == hid
        ]
        days.sort(key=lambda row: str(row.get("usage_date") or ""))
        months = [
            row
            for (household_id, _), row in monthly_latest.items()
            if household_id == hid
        ]
        months.sort(key=lambda row: str(row.get("bill_month") or ""))
        price = 0.0
        if months:
            price = _num(months[-1].get("avg_price"))
        if price <= 0:
            price = _num(balance.get("avg_price"))
        forecast = forecast_from_days(_num(balance.get("balance_yuan")), days, price)
        households.append(
            {
                "household_id": hid,
                "cons_no_tail": balance.get("cons_no_tail") or (days[-1].get("cons_no_tail") if days else ""),
                "household_name": balance.get("household_name")
                or (days[-1].get("household_name") if days else hid),
                "account_mask": balance.get("account_mask") or "",
                "balance_yuan": _num(balance.get("balance_yuan")),
                "amt_time": balance.get("amt_time") or "",
                "avg_price": price,
                "forecast": forecast,
            }
        )

    fetch_status = None
    if latest_fetch:
        fetch_status = {
            "status": latest_fetch.get("status"),
            "error_code": latest_fetch.get("error_code") or "",
            "error_message": latest_fetch.get("error_message") or "",
            "household_count": int(_num(latest_fetch.get("household_count"))),
            "balance_written": int(_num(latest_fetch.get("balance_written"))),
            "daily_written": int(_num(latest_fetch.get("daily_written"))),
            "duration_ms": int(_num(latest_fetch.get("duration_ms"))),
            "login_expired": int(_num(latest_fetch.get("login_expired"))),
            "time": int(latest_fetch.get("__time__") or 0),
            "stale": stale,
        }
    elif stale:
        fetch_status = {
            "status": "missing",
            "error_message": "今日取数未执行",
            "stale": True,
            "time": 0,
        }

    return {"generated_at": now, "fetch": fetch_status, "households": households}
