from __future__ import annotations

import time
from typing import Any

from unicom_monitor.mapping import METRIC, as_float, forecast_from_usage
from unicom_monitor.timeutil import now_beijing


def latest_row(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not rows:
        return None
    return sorted(
        rows,
        key=lambda row: (int(row.get("__time__") or 0), int(row.get("ingested_at") or 0)),
        reverse=True,
    )[0]


def build_panel(log_store: Any, now: int | None = None) -> dict[str, Any]:
    now = now or int(time.time())
    day = 24 * 3600
    fetch_rows = log_store.query(
        f"metric: {METRIC} and event_type: fetch_log and stage: done", now - 7 * day, now + 60, limit=20
    )
    latest_fetch = latest_row(fetch_rows)
    stale = True
    if latest_fetch:
        stale = now - int(latest_fetch.get("__time__") or 0) > 26 * 3600

    balance = latest_row(log_store.query(f"metric: {METRIC} and event_type: balance", now - 14 * day, now + 60, limit=20)) or {}
    usage = (
        latest_row(log_store.query(f"metric: {METRIC} and event_type: usage_snapshot", now - 14 * day, now + 60, limit=20))
        or {}
    )
    packs = log_store.query(f"metric: {METRIC} and event_type: resource_pack", now - 3 * day, now + 60, limit=50)
    latest_packs: dict[str, dict[str, Any]] = {}
    for row in packs:
        key = f"{row.get('pack_name')}|{row.get('pack_item')}|{row.get('flow_type')}"
        prev = latest_packs.get(key)
        if prev is None or int(row.get("ingested_at") or 0) >= int(prev.get("ingested_at") or 0):
            latest_packs[key] = row

    forecast = forecast_from_usage(
        as_float(usage.get("general_remain_gb")),
        as_float(usage.get("general_used_mb")),
        now_beijing(),
    )
    fetch_status = None
    if latest_fetch:
        fetch_status = {
            "status": latest_fetch.get("status"),
            "error_code": latest_fetch.get("error_code") or "",
            "error_message": latest_fetch.get("error_message") or "",
            "login_expired": int(as_float(latest_fetch.get("login_expired"))),
            "billing_hold": int(as_float(latest_fetch.get("billing_hold"))),
            "time": int(latest_fetch.get("__time__") or 0),
            "stale": stale,
        }
    elif stale:
        fetch_status = {"status": "missing", "error_message": "今日取数未执行", "stale": True, "time": 0}

    return {
        "generated_at": now,
        "fetch": fetch_status,
        "phone_mask": balance.get("phone_mask") or usage.get("phone_mask") or "",
        "phone_tail": balance.get("phone_tail") or usage.get("phone_tail") or "",
        "card_role": usage.get("card_role") or balance.get("card_role") or "",
        "package_name": usage.get("package_name") or balance.get("package_name") or "",
        "balance_yuan": as_float(balance.get("balance_yuan")),
        "real_fee_yuan": as_float(balance.get("real_fee_yuan")),
        "carry_yuan": as_float(balance.get("carry_yuan")),
        "owed_yuan": as_float(balance.get("owed_yuan")),
        "general_remain_gb": as_float(usage.get("general_remain_gb")),
        "general_used_mb": as_float(usage.get("general_used_mb")),
        "exclusive_remain_gb": as_float(usage.get("exclusive_remain_gb")),
        "voice_remain_min": as_float(usage.get("voice_remain_min")),
        "sms_remain": as_float(usage.get("sms_remain")),
        "sms_exceed": as_float(usage.get("sms_exceed")),
        "flow_warn": int(as_float(usage.get("flow_warn"))),
        "source_updated_at": usage.get("source_updated_at") or "",
        "forecast": forecast,
        "packs": [
            {
                "pack_name": row.get("pack_name") or "",
                "pack_item": row.get("pack_item") or "",
                "flow_type": row.get("flow_type") or "",
                "total_mb": as_float(row.get("total_mb")),
                "used_mb": as_float(row.get("used_mb")),
                "remain_mb": as_float(row.get("remain_mb")),
                "used_percent": as_float(row.get("used_percent")),
                "unlimited": int(as_float(row.get("unlimited"))),
            }
            for row in latest_packs.values()
        ],
    }
