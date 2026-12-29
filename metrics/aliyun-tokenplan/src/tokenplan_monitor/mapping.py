from __future__ import annotations

import calendar
import re
from datetime import datetime
from typing import Any

from tokenplan_monitor.timeutil import BEIJING, unix_seconds

METRIC_NAME = "aliyun-tokenplan"
SOURCE_NAME = "aliyun-modelstudio"
TOKENPLAN_ARTICLES = {"sfm_tokenplansolo_public_cn", "sfm_tokenplansoloaddon_public_cn"}


def as_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def as_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def ms_to_sec(value: Any) -> int:
    raw = as_int(value, 0)
    if raw <= 0:
        return 0
    return raw // 1000 if raw > 10_000_000_000 else raw


def subtract_one_month_beijing(dt: datetime) -> datetime:
    local = dt.astimezone(BEIJING)
    year = local.year
    month = local.month - 1
    if month == 0:
        year -= 1
        month = 12
    last_day = calendar.monthrange(year, month)[1]
    return local.replace(year=year, month=month, day=min(local.day, last_day))


def infer_cycle_bounds(subscription: dict[str, Any], usage: dict[str, Any], collected_at: datetime) -> tuple[int, int]:
    cycle_end_sec = ms_to_sec(usage.get("per1MonthResetTime")) or ms_to_sec(subscription.get("endTime"))
    if cycle_end_sec <= 0:
        # Fallback to current Beijing calendar month.
        local = collected_at.astimezone(BEIJING)
        start_dt = datetime(local.year, local.month, 1, 0, 0, tzinfo=BEIJING)
        next_month = datetime(local.year + (1 if local.month == 12 else 0), 1 if local.month == 12 else local.month + 1, 1, 0, 0, tzinfo=BEIJING)
        return int(start_dt.timestamp()), int(next_month.timestamp())

    end_dt = datetime.fromtimestamp(cycle_end_sec, tz=BEIJING)
    start_dt = subtract_one_month_beijing(end_dt)
    start_sec = int(start_dt.timestamp())

    sub_start_sec = ms_to_sec(subscription.get("startTime"))
    if sub_start_sec > start_sec and sub_start_sec < cycle_end_sec:
        start_sec = sub_start_sec
    return start_sec, cycle_end_sec


def extract_tokenplan_spend(billing: dict[str, Any] | None) -> float:
    if not isinstance(billing, dict):
        return 0.0
    groups = billing.get("groups")
    if not isinstance(groups, list):
        return 0.0
    for group in groups:
        if not isinstance(group, dict):
            continue
        articles = set(group.get("articleCodes") or [])
        if group.get("key") == "subscription" or (articles & TOKENPLAN_ARTICLES):
            return round(as_float(group.get("amount"), 0.0), 2)
    return 0.0


def tail_of(value: str, length: int = 6) -> str:
    text = str(value or "").strip()
    if len(text) <= length:
        return text
    return text[-length:]


def snapshot_from_payloads(
    *,
    account_label: str,
    subscription: dict[str, Any],
    usage: dict[str, Any],
    addon_summary: dict[str, Any],
    addon_list: dict[str, Any],
    billing: dict[str, Any] | None,
    collected_at: datetime,
) -> dict[str, Any]:
    plan_total = max(0.0, as_float(usage.get("per1MonthTotalCredits")))
    plan_used = max(0.0, as_float(usage.get("per1MonthUsedCredits")))
    plan_remain = max(0.0, plan_total - plan_used)
    promo_total = max(0.0, as_float(usage.get("promoTotalCredits")))
    promo_used = max(0.0, as_float(usage.get("promoUsedCredits")))
    promo_remain = max(0.0, promo_total - promo_used)

    raw_pct = as_float(usage.get("per1MonthPercentage"), -1.0)
    if raw_pct >= 0:
        plan_used_percent = round(raw_pct * 100.0 if raw_pct <= 1.0 else raw_pct, 2)
    elif plan_total > 0:
        plan_used_percent = round((plan_used / plan_total) * 100.0, 2)
    else:
        plan_used_percent = 0.0

    raw_items = addon_list.get("items") if isinstance(addon_list, dict) else []
    if not isinstance(raw_items, list):
        raw_items = []

    packs: list[dict[str, Any]] = []
    nonempty_count = 0
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        rem = max(0.0, as_float(item.get("remainingCredits")))
        tot = max(0.0, as_float(item.get("totalCredits")))
        if rem > 0:
            nonempty_count += 1
        packs.append(
            {
                "addon_id_tail": tail_of(str(item.get("orderId") or "")),
                "addon_tier": str(item.get("addonTier") or "extrabundle"),
                "total_credits": round(tot, 2),
                "remain_credits": round(rem, 2),
                "start_at": ms_to_sec(item.get("startTime")),
                "end_at": ms_to_sec(item.get("endTime")),
                "remaining_days": as_int(item.get("remainingDays"), 0),
                "pack_status": str(item.get("status") or ""),
            }
        )

    addon_remain = max(0.0, as_float(addon_summary.get("remainingCredits")))
    addon_total = max(0.0, as_float(addon_summary.get("totalCredits")))
    addon_active = as_int(addon_summary.get("activeCount"), len(packs))
    addon_nearest_expire = ms_to_sec(addon_summary.get("nearestExpireTime"))
    if addon_remain == 0.0 and packs:
        addon_remain = sum(p["remain_credits"] for p in packs)
    if addon_total == 0.0 and packs:
        addon_total = sum(p["total_credits"] for p in packs)

    cycle_start, cycle_end = infer_cycle_bounds(subscription, usage, collected_at)

    # Effective addon capacity entering or purchased in the current cycle:
    # - Addons bought in this cycle contribute their full total_credits.
    # - Addons bought before this cycle only contribute their current remaining credits (exhausted prior-cycle packs are 0).
    addon_cycle_credits = 0.0
    for pack in packs:
        if pack["start_at"] >= cycle_start:
            addon_cycle_credits += pack["total_credits"]
        elif pack["remain_credits"] > 0:
            addon_cycle_credits += pack["remain_credits"]
    if addon_cycle_credits < addon_remain:
        addon_cycle_credits = addon_remain

    bill_month = collected_at.astimezone(BEIJING).strftime("%Y-%m")
    month_spend = extract_tokenplan_spend(billing)

    return {
        "account_label": account_label or "quanxi",
        "plan_tier": str(subscription.get("specCode") or ""),
        "instance_tail": tail_of(str(subscription.get("instanceCode") or "")),
        "sub_status": str(subscription.get("status") or ""),
        "auto_renew": 1 if subscription.get("autoRenewFlag") else 0,
        "cycle_start": cycle_start,
        "cycle_end": cycle_end,
        "plan_total_credits": round(plan_total, 2),
        "plan_used_credits": round(plan_used, 2),
        "plan_remain_credits": round(plan_remain, 2),
        "plan_used_percent": plan_used_percent,
        "promo_total_credits": round(promo_total, 2),
        "promo_used_credits": round(promo_used, 2),
        "promo_remain_credits": round(promo_remain, 2),
        "addon_active_count": addon_active,
        "addon_nonempty_count": nonempty_count,
        "addon_total_credits": round(addon_total, 2),
        "addon_remain_credits": round(addon_remain, 2),
        "addon_cycle_credits": round(addon_cycle_credits, 2),
        "addon_nearest_expire": addon_nearest_expire,
        "bill_month": bill_month,
        "month_spend_yuan": month_spend,
        "packs": packs,
    }


def records_from_snapshot(snapshot: dict[str, Any], collected_at: datetime) -> tuple[list[dict[str, Any]], dict[str, int]]:
    ts = unix_seconds(collected_at)
    common = {
        "metric": METRIC_NAME,
        "source": SOURCE_NAME,
        "ingested_at": ts,
        "account_label": snapshot.get("account_label") or "quanxi",
        "plan_tier": snapshot.get("plan_tier") or "",
        "instance_tail": snapshot.get("instance_tail") or "",
    }
    usage_record = {
        **common,
        "__time__": ts,
        "event_type": "usage_snapshot",
        "sub_status": snapshot.get("sub_status") or "",
        "auto_renew": int(snapshot.get("auto_renew") or 0),
        "cycle_start": int(snapshot.get("cycle_start") or 0),
        "cycle_end": int(snapshot.get("cycle_end") or 0),
        "plan_total_credits": float(snapshot.get("plan_total_credits") or 0.0),
        "plan_used_credits": float(snapshot.get("plan_used_credits") or 0.0),
        "plan_remain_credits": float(snapshot.get("plan_remain_credits") or 0.0),
        "plan_used_percent": float(snapshot.get("plan_used_percent") or 0.0),
        "promo_total_credits": float(snapshot.get("promo_total_credits") or 0.0),
        "promo_used_credits": float(snapshot.get("promo_used_credits") or 0.0),
        "addon_active_count": int(snapshot.get("addon_active_count") or 0),
        "addon_nonempty_count": int(snapshot.get("addon_nonempty_count") or 0),
        "addon_total_credits": float(snapshot.get("addon_total_credits") or 0.0),
        "addon_remain_credits": float(snapshot.get("addon_remain_credits") or 0.0),
        "addon_cycle_credits": float(snapshot.get("addon_cycle_credits") or 0.0),
        "addon_nearest_expire": int(snapshot.get("addon_nearest_expire") or 0),
        "bill_month": snapshot.get("bill_month") or "",
        "month_spend_yuan": float(snapshot.get("month_spend_yuan") or 0.0),
    }

    records = [usage_record]
    packs = snapshot.get("packs") or []
    for pack in packs:
        records.append(
            {
                **common,
                "__time__": ts,
                "event_type": "addon_pack",
                "addon_id_tail": pack.get("addon_id_tail") or "",
                "addon_tier": pack.get("addon_tier") or "",
                "total_credits": float(pack.get("total_credits") or 0.0),
                "remain_credits": float(pack.get("remain_credits") or 0.0),
                "start_at": int(pack.get("start_at") or 0),
                "end_at": int(pack.get("end_at") or 0),
                "remaining_days": int(pack.get("remaining_days") or 0),
                "pack_status": pack.get("pack_status") or "",
            }
        )

    counts = {"usage_written": 1, "addon_written": len(packs)}
    return records, counts


def fetch_log_record(
    *,
    run_id: str,
    status: str,
    stage: str,
    ingested_at: int,
    snapshot: dict[str, Any] | None = None,
    usage_written: int = 0,
    addon_written: int = 0,
    duration_ms: int = 0,
    error_code: str = "",
    error_message: str = "",
    login_expired: int = 0,
) -> dict[str, Any]:
    snap = snapshot or {}
    return {
        "__time__": ingested_at,
        "metric": METRIC_NAME,
        "event_type": "fetch_log",
        "source": SOURCE_NAME,
        "ingested_at": ingested_at,
        "account_label": snap.get("account_label") or "",
        "plan_tier": snap.get("plan_tier") or "",
        "instance_tail": snap.get("instance_tail") or "",
        "run_id": run_id,
        "status": status,
        "stage": stage,
        "usage_written": usage_written,
        "addon_written": addon_written,
        "duration_ms": duration_ms,
        "error_code": error_code,
        "error_message": sanitize_error(error_message),
        "login_expired": login_expired,
    }


def sanitize_error(message: str) -> str:
    text = str(message or "").strip()
    text = re.sub(r"LTAI[A-Za-z0-9]{10,}", "LTAI***", text)
    text = re.sub(r"sk-[A-Za-z0-9._-]{8,}", "sk-***", text)
    text = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]{8,}", "Bearer ***", text, flags=re.IGNORECASE)
    text = re.sub(r"(?i)(access_key_secret|secret|token|signature|password)=([^&\s,;]+)", r"\1=***", text)
    return text[:240]


def classify_error(message: str, explicit_code: str = "", auth_error: bool = False) -> str:
    if explicit_code in {
        "login_expired",
        "upstream_timeout",
        "upstream_error",
        "parse_error",
        "sls_write_error",
        "unknown",
    }:
        return explicit_code
    if auth_error:
        return "login_expired"
    lower = (message or "").lower()
    if any(
        k in lower
        for k in (
            "notlogined",
            "notauthorised",
            "invalidaccesskey",
            "signaturedoesnotmatch",
            "nopermission",
            "缺少 tokenplan 凭据",
            "登录",
            "鉴权",
        )
    ):
        return "login_expired"
    if "sls" in lower and ("写" in lower or "put" in lower):
        return "sls_write_error"
    if "timeout" in lower or "timed out" in lower or "超时" in lower:
        return "upstream_timeout"
    if "json" in lower or "解析" in lower or "parse" in lower:
        return "parse_error"
    if "http" in lower or "网络" in lower or "接口" in lower:
        return "upstream_error"
    return "unknown"
