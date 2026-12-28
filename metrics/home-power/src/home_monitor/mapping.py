from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta
from typing import Any

from home_monitor.timeutil import BEIJING, day_start_unix, month_start_unix, now_beijing, unix_seconds

METRIC = "home-power"
SOURCE = "sgcc-power"
PENDING_DAYS = 2
PHONE_RE = re.compile(r"1\d{10}")
TOKEN_RE = re.compile(r"(token|验证码|code_key)[=: ]+\S+", re.I)


def household_id_of(household: dict[str, Any]) -> str:
    existing = str(household.get("id") or "").strip()
    if existing:
        return existing
    tail = str(household.get("cons_no_tail") or "")
    pro = str(household.get("pro_no") or "")
    digest = hashlib.sha256(f"{pro}:{tail}".encode("utf-8")).hexdigest()
    return digest[:16]


def display_name(household: dict[str, Any]) -> str:
    tail = str(household.get("cons_no_tail") or "").strip()
    if tail:
        return f"户号尾号 {tail}"
    return "未命名户号"


def mask_account(account: dict[str, Any], household: dict[str, Any]) -> str:
    mask = str(account.get("phone_mask") or household.get("account") or "").strip()
    return PHONE_RE.sub(lambda m: m.group(0)[:3] + "****" + m.group(0)[-4:], mask)


def sanitize_error(message: str) -> str:
    text = str(message or "").strip()
    text = PHONE_RE.sub(lambda m: m.group(0)[:3] + "****" + m.group(0)[-4:], text)
    text = TOKEN_RE.sub("[redacted]", text)
    text = re.sub(r"\b\d{10,}\b", lambda m: m.group(0)[-6:], text)
    return text[:180]


def classify_error(message: str, login_expired: bool = False) -> str:
    text = (message or "").lower()
    if login_expired or "登录" in (message or "") and ("过期" in message or "失效" in message or "重新登录" in message):
        return "login_expired"
    if "timeout" in text or "超时" in (message or ""):
        return "upstream_timeout"
    if "parse" in text or "解析" in (message or "") or "json" in text:
        return "parse_error"
    if "sls" in text or "logstore" in text or "写入" in (message or ""):
        return "sls_write_error"
    if message:
        return "upstream_error"
    return "unknown"


def data_status(usage_date: str, usage_kwh: float, today: datetime | None = None) -> str:
    today = today or now_beijing()
    try:
        day = datetime.strptime(usage_date, "%Y-%m-%d").replace(tzinfo=BEIJING)
    except ValueError:
        return "missing"
    age_days = (today.date() - day.date()).days
    if usage_kwh > 0:
        return "ready"
    if 0 <= age_days <= PENDING_DAYS:
        return "pending"
    return "missing"


def common_fields(
    *,
    household: dict[str, Any] | None,
    account: dict[str, Any] | None,
    ingested_at: int,
) -> dict[str, Any]:
    household = household or {}
    account = account or {}
    tail = str(household.get("cons_no_tail") or "")
    return {
        "metric": METRIC,
        "household_id": household_id_of(household) if household else "",
        "cons_no_tail": tail,
        "household_name": display_name(household) if household else "",
        "account_mask": mask_account(account, household),
        "source": SOURCE,
        "ingested_at": ingested_at,
    }


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def balance_record(
    household: dict[str, Any],
    account: dict[str, Any],
    ingested_at: int,
    collected_at: int,
) -> dict[str, Any]:
    rec = common_fields(household=household, account=account, ingested_at=ingested_at)
    rec.update(
        {
            "event_type": "balance",
            "__time__": collected_at,
            "balance_yuan": _as_float(household.get("balance")),
            "payable_yuan": _as_float(household.get("payable")),
            "is_prepay": 1 if household.get("is_prepay") else 0,
            "balance_mode": str(household.get("balance_mode") or "balance"),
            "amt_time": str(household.get("amt_time") or ""),
            "avg_price": _as_float(household.get("avg_price")),
            "year_avg_price": _as_float(household.get("year_avg_price")),
        }
    )
    return rec


def daily_record(
    household: dict[str, Any],
    account: dict[str, Any],
    day: dict[str, Any],
    ingested_at: int,
    source_updated_at: str,
    today: datetime | None = None,
) -> dict[str, Any] | None:
    usage_date = str(day.get("date") or day.get("usage_date") or "").strip()
    if not usage_date:
        return None
    usage_kwh = _as_float(day.get("total", day.get("usage_kwh")))
    rec = common_fields(household=household, account=account, ingested_at=ingested_at)
    rec.update(
        {
            "event_type": "daily_usage",
            "__time__": day_start_unix(usage_date),
            "usage_date": usage_date,
            "usage_kwh": usage_kwh,
            "valley_kwh": _as_float(day.get("valley", day.get("valley_kwh"))),
            "flat_kwh": _as_float(day.get("flat", day.get("flat_kwh"))),
            "peak_kwh": _as_float(day.get("peak", day.get("peak_kwh"))),
            "tip_kwh": _as_float(day.get("tip", day.get("tip_kwh"))),
            "data_status": data_status(usage_date, usage_kwh, today=today),
            "source_updated_at": source_updated_at,
        }
    )
    return rec


def monthly_record(
    household: dict[str, Any],
    account: dict[str, Any],
    month: dict[str, Any],
    ingested_at: int,
) -> dict[str, Any] | None:
    bill_month = str(month.get("ym") or month.get("bill_month") or "").strip()
    if len(bill_month) < 7:
        return None
    bill_month = bill_month[:7]
    usage_kwh = _as_float(month.get("pq", month.get("usage_kwh")))
    fee_yuan = _as_float(month.get("fee", month.get("fee_yuan")))
    avg_price = round(fee_yuan / usage_kwh, 4) if usage_kwh > 0 else 0.0
    rec = common_fields(household=household, account=account, ingested_at=ingested_at)
    rec.update(
        {
            "event_type": "monthly_bill",
            "__time__": month_start_unix(bill_month),
            "bill_month": bill_month,
            "usage_kwh": usage_kwh,
            "fee_yuan": fee_yuan,
            "avg_price": avg_price,
        }
    )
    return rec


def fetch_log_record(
    *,
    run_id: str,
    status: str,
    stage: str,
    ingested_at: int,
    household_count: int = 0,
    balance_written: int = 0,
    daily_written: int = 0,
    bill_written: int = 0,
    duration_ms: int = 0,
    error_code: str = "",
    error_message: str = "",
    login_expired: int = 0,
    household: dict[str, Any] | None = None,
    account: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rec = common_fields(household=household, account=account, ingested_at=ingested_at)
    rec.update(
        {
            "event_type": "fetch_log",
            "__time__": ingested_at,
            "run_id": run_id,
            "status": status,
            "stage": stage,
            "household_count": household_count,
            "balance_written": balance_written,
            "daily_written": daily_written,
            "bill_written": bill_written,
            "duration_ms": duration_ms,
            "error_code": error_code,
            "error_message": sanitize_error(error_message),
            "login_expired": login_expired,
        }
    )
    return rec


def records_from_state(
    state: dict[str, Any],
    history_daily: dict[str, list[dict[str, Any]]] | None = None,
    history_monthly: dict[str, list[dict[str, Any]]] | None = None,
    collected_at: datetime | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int], list[dict[str, Any]]]:
    collected_at = collected_at or now_beijing()
    ingested_at = unix_seconds(collected_at)
    history_daily = history_daily or {}
    history_monthly = history_monthly or {}
    records: list[dict[str, Any]] = []
    household_errors: list[dict[str, Any]] = []
    counts = {"household_count": 0, "balance_written": 0, "daily_written": 0, "bill_written": 0}

    accounts = state.get("accounts") or []
    if not accounts:
        household_errors.append(
            {
                "household": {},
                "account": {},
                "error": "登录已过期，请重新登录",
                "login_expired": True,
            }
        )
        return records, counts, household_errors

    for account in accounts:
        login_expired = bool(account.get("login_expired"))
        for household in account.get("households") or []:
            counts["household_count"] += 1
            hid = household_id_of(household)
            error = str(household.get("error") or account.get("error") or "")
            if error or login_expired or not account.get("logged_in", True):
                household_errors.append(
                    {
                        "household": household,
                        "account": account,
                        "error": error or ("登录已过期，请重新登录" if login_expired else "户号取数失败"),
                        "login_expired": login_expired or not account.get("logged_in", True),
                    }
                )
            if household.get("balance") is not None or household.get("amt_time"):
                records.append(balance_record(household, account, ingested_at, ingested_at))
                counts["balance_written"] += 1

            days_by_date: dict[str, dict[str, Any]] = {}
            for day in history_daily.get(hid) or []:
                date = str(day.get("date") or day.get("usage_date") or "")
                if date:
                    days_by_date[date] = day
            for day in household.get("days") or []:
                date = str(day.get("date") or "")
                if date:
                    days_by_date[date] = day
            source_updated_at = str(household.get("updated_at") or state.get("updated_at") or "")
            for date in sorted(days_by_date):
                rec = daily_record(
                    household,
                    account,
                    days_by_date[date],
                    ingested_at,
                    source_updated_at,
                    today=collected_at,
                )
                if rec:
                    records.append(rec)
                    counts["daily_written"] += 1

            months_by_ym: dict[str, dict[str, Any]] = {}
            for month in history_monthly.get(hid) or []:
                ym = str(month.get("ym") or month.get("bill_month") or "")[:7]
                if ym:
                    months_by_ym[ym] = month
            for month in household.get("months") or []:
                ym = str(month.get("ym") or "")[:7]
                if ym:
                    months_by_ym[ym] = month
            last_month = household.get("last_month")
            if isinstance(last_month, dict):
                ym = str(last_month.get("ym") or "")[:7]
                if ym:
                    months_by_ym[ym] = last_month
            for ym in sorted(months_by_ym):
                rec = monthly_record(household, account, months_by_ym[ym], ingested_at)
                if rec:
                    records.append(rec)
                    counts["bill_written"] += 1

        if (account.get("login_expired") or not account.get("logged_in", True)) and not account.get("households"):
            household_errors.append(
                {
                    "household": {},
                    "account": account,
                    "error": account.get("error") or "登录已过期，请重新登录",
                    "login_expired": True,
                }
            )

    return records, counts, household_errors


def forecast_from_days(balance: float, days: list[dict[str, Any]], price: float) -> dict[str, Any]:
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
        kwh = max(0.0, _as_float(d.get("usage_kwh", d.get("total"))))
        status = str(d.get("data_status") or "")
        if status == "pending" and kwh <= 0:
            continue
        kwh_by_date[date_str] = kwh
        published_dates.append(date_str)

    if not published_dates:
        return {
            "avg_kwh": 0.0,
            "price": price,
            "daily_cost": 0.0,
            "remain_days": None,
            "week_total": 0.0,
            "days": [],
        }

    latest = max(published_dates)
    end_dt = datetime.strptime(latest, "%Y-%m-%d")
    window = []
    for offset in range(6, -1, -1):
        day_str = (end_dt - timedelta(days=offset)).strftime("%Y-%m-%d")
        window.append({"date": day_str, "kwh": kwh_by_date.get(day_str, 0.0)})

    if price <= 0:
        return {
            "avg_kwh": 0.0,
            "price": price,
            "daily_cost": 0.0,
            "remain_days": None,
            "week_total": 0.0,
            "latest_date": latest,
            "exhaust_date": None,
            "days": window,
        }

    week_total = sum(d["kwh"] for d in window)
    avg_kwh = week_total / len(window)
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
        "week_total": round(week_total, 2),
        "latest_date": latest,
        "exhaust_date": exhaust,
        "days": window,
    }
