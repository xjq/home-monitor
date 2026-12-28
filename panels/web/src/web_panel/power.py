from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from typing import Any

PHONE_RE = re.compile(r"1\d{10}")
TOKEN_RE = re.compile(r"(token|验证码|code_key|cookie|ecs_token|token_online)[=: ]+\S+", re.I)


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def sanitize_error(message: str) -> str:
    text = str(message or "").strip()
    text = PHONE_RE.sub(lambda m: m.group(0)[:3] + "****" + m.group(0)[-4:], text)
    text = TOKEN_RE.sub("[redacted]", text)
    text = re.sub(r"\b\d{10,}\b", lambda m: m.group(0)[-6:], text)
    return text[:180]


FORECAST_WINDOW_DAYS = 30


def forecast_from_days(
    balance: float,
    days: list[dict[str, Any]],
    price: float,
    window_days: int = FORECAST_WINDOW_DAYS,
) -> dict[str, Any]:
    kwh_by_date: dict[str, float] = {}
    published_dates: list[str] = []
    for d in days:
        date_str = str(d.get("usage_date") or d.get("date") or "").strip()
        if not date_str:
            continue
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            continue
        kwh = max(0.0, as_float(d.get("usage_kwh", d.get("total"))))
        status = str(d.get("data_status") or "")
        if status == "pending" and kwh <= 0:
            continue
        kwh_by_date[date_str] = kwh
        published_dates.append(date_str)

    if not published_dates:
        return {
            "avg_kwh": 0.0,
            "price": round(price, 4),
            "daily_cost": 0.0,
            "remain_days": None,
            "window_days": window_days,
            "total_kwh": 0.0,
            "latest_date": "",
            "exhaust_date": None,
            "days": [],
        }

    latest = max(published_dates)
    end_dt = datetime.strptime(latest, "%Y-%m-%d")
    window = []
    for offset in range(window_days - 1, -1, -1):
        day_str = (end_dt - timedelta(days=offset)).strftime("%Y-%m-%d")
        window.append({"date": day_str, "kwh": kwh_by_date.get(day_str, 0.0)})

    total_kwh = sum(d["kwh"] for d in window)
    avg_kwh = total_kwh / len(window)

    if price <= 0:
        return {
            "avg_kwh": round(avg_kwh, 2),
            "price": round(price, 4),
            "daily_cost": 0.0,
            "remain_days": None,
            "window_days": len(window),
            "total_kwh": round(total_kwh, 2),
            "latest_date": latest,
            "exhaust_date": None,
            "days": window,
        }

    daily_cost = avg_kwh * price
    remain_days = balance / daily_cost if daily_cost > 0 else None
    exhaust = None
    if remain_days is not None:
        exhaust = (end_dt + timedelta(days=int(remain_days))).strftime("%Y-%m-%d")
    return {
        "avg_kwh": round(avg_kwh, 2),
        "price": round(price, 4),
        "daily_cost": round(daily_cost, 2),
        "remain_days": None if remain_days is None else round(remain_days, 1),
        "window_days": len(window),
        "total_kwh": round(total_kwh, 2),
        "latest_date": latest,
        "exhaust_date": exhaust,
        "days": window,
    }


def latest_by_key(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        ident = str(row.get(key) or "")
        if not ident:
            continue
        prev = out.get(ident)
        if prev is None or int(row.get("__time__") or 0) >= int(prev.get("__time__") or 0):
            if prev and int(row.get("__time__") or 0) == int(prev.get("__time__") or 0):
                if int(row.get("ingested_at") or 0) < int(prev.get("ingested_at") or 0):
                    continue
            out[ident] = row
    return out


def build_power_section(log_store: Any, now: int | None = None) -> dict[str, Any]:
    now = now or int(time.time())
    day = 24 * 3600
    fetch_rows = log_store.query(
        "metric: home-power and event_type: fetch_log and stage: done",
        now - 7 * day,
        now + 60,
        limit=20,
    )
    fetch_rows = sorted(fetch_rows, key=lambda row: int(row.get("__time__") or 0), reverse=True)
    latest_fetch = fetch_rows[0] if fetch_rows else None
    stale = True
    if latest_fetch:
        stale = now - int(latest_fetch.get("__time__") or 0) > 26 * 3600

    balances = latest_by_key(
        log_store.query("metric: home-power and event_type: balance", now - 14 * day, now + 60, limit=100),
        "household_id",
    )
    daily_rows = log_store.query("metric: home-power and event_type: daily_usage", now - 40 * day, now + day, limit=3000)
    monthly_rows = log_store.query("metric: home-power and event_type: monthly_bill", now - 400 * day, now + day, limit=200)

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
        days = [row for (household_id, _), row in daily_latest.items() if household_id == hid]
        days.sort(key=lambda row: str(row.get("usage_date") or ""))
        months = [row for (household_id, _), row in monthly_latest.items() if household_id == hid]
        months.sort(key=lambda row: str(row.get("bill_month") or ""))
        price = 0.0
        last_month = None
        if months:
            latest_month = months[-1]
            price = as_float(latest_month.get("avg_price"))
            last_month = {
                "bill_month": str(latest_month.get("bill_month") or ""),
                "usage_kwh": round(as_float(latest_month.get("usage_kwh")), 2),
                "fee_yuan": round(as_float(latest_month.get("fee_yuan")), 2),
                "avg_price": round(as_float(latest_month.get("avg_price")), 4),
            }
        if price <= 0:
            price = as_float(balance.get("avg_price"))
        forecast = forecast_from_days(as_float(balance.get("balance_yuan")), days, price)
        households.append(
            {
                "household_id": hid,
                "cons_no_tail": balance.get("cons_no_tail") or (days[-1].get("cons_no_tail") if days else ""),
                "household_name": balance.get("household_name") or (days[-1].get("household_name") if days else hid),
                "account_mask": balance.get("account_mask") or "",
                "balance_yuan": round(as_float(balance.get("balance_yuan")), 2),
                "amt_time": balance.get("amt_time") or "",
                "avg_price": round(price, 4),
                "last_month": last_month,
                "forecast": forecast,
            }
        )

    fetch_status = None
    if latest_fetch:
        fetch_status = {
            "status": latest_fetch.get("status"),
            "error_code": latest_fetch.get("error_code") or "",
            "error_message": latest_fetch.get("error_message") or "",
            "household_count": int(as_float(latest_fetch.get("household_count"))),
            "balance_written": int(as_float(latest_fetch.get("balance_written"))),
            "daily_written": int(as_float(latest_fetch.get("daily_written"))),
            "duration_ms": int(as_float(latest_fetch.get("duration_ms"))),
            "login_expired": int(as_float(latest_fetch.get("login_expired"))),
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

    return {"fetch": fetch_status, "households": households}
