from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Any

from web_panel.power import as_float
from web_panel.timeutil import BEIJING, now_beijing


def latest_row(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not rows:
        return None
    return sorted(
        rows,
        key=lambda row: (int(row.get("__time__") or 0), int(row.get("ingested_at") or 0)),
        reverse=True,
    )[0]


def forecast_from_usage(remain_gb: float, used_mb: float, collected_at: datetime | None = None) -> dict[str, Any]:
    collected_at = collected_at or now_beijing()
    day = max(collected_at.day, 1)
    used_gb = used_mb / 1024 if used_mb else 0.0
    avg = used_gb / day if day else 0.0
    remain_days = remain_gb / avg if avg > 0 else None
    exhaust = None
    if remain_days is not None:
        exhaust = (collected_at.date() + timedelta(days=int(remain_days))).isoformat()
    return {
        "avg_gb": round(avg, 2),
        "remain_days": None if remain_days is None else round(remain_days, 1),
        "exhaust_date": exhaust,
        "used_gb": round(used_gb, 2),
        "remain_gb": round(remain_gb, 2),
        "day_of_month": day,
    }


def _month_bounds(dt: datetime) -> tuple[datetime, datetime]:
    start = datetime(dt.year, dt.month, 1, 0, 0, tzinfo=BEIJING)
    if dt.month == 12:
        end = datetime(dt.year + 1, 1, 1, 0, 0, tzinfo=BEIJING)
    else:
        end = datetime(dt.year, dt.month + 1, 1, 0, 0, tzinfo=BEIJING)
    return start, end


def build_monthly_curve(
    usage_rows: list[dict[str, Any]],
    collected_at: datetime,
    fallback_usage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    month_start, month_end = _month_bounds(collected_at)
    start_ts = int(month_start.timestamp())
    end_ts = int(month_end.timestamp())
    span = max(float(end_ts - start_ts), 1.0)
    elapsed_ratio = max(0.0, min(1.0, (collected_at.timestamp() - start_ts) / span))
    ideal_remain_pct = round((1.0 - elapsed_ratio) * 100.0, 1)

    in_month = []
    for row in usage_rows:
        ts = int(row.get("__time__") or 0)
        if start_ts <= ts <= end_ts:
            in_month.append((ts, int(row.get("ingested_at") or 0), row))
    in_month.sort(key=lambda item: (item[0], item[1]))

    # Keep the latest snapshot per timestamp to avoid duplicate x coordinates.
    deduped: list[tuple[int, dict[str, Any]]] = []
    for ts, _, row in in_month:
        if deduped and deduped[-1][0] == ts:
            deduped[-1] = (ts, row)
        else:
            deduped.append((ts, row))

    points: list[dict[str, Any]] = []
    latest_total_gb: float | None = None
    for ts, row in deduped:
        remain_gb = max(0.0, as_float(row.get("general_remain_gb")))
        used_gb = max(0.0, as_float(row.get("general_used_mb")) / 1024.0)
        total_gb = remain_gb + used_gb
        if total_gb <= 0:
            continue
        latest_total_gb = total_gb
        remain_ratio = max(0.0, min(1.0, remain_gb / total_gb))
        progress = max(0.0, min(1.0, (ts - start_ts) / span))
        points.append(
            {
                "time": ts,
                "progress": round(progress, 4),
                "remain_pct": round(remain_ratio * 100.0, 1),
            }
        )

    if points and points[0]["progress"] > 0.0:
        points.insert(0, {"time": start_ts, "progress": 0.0, "remain_pct": 100.0})

    if points:
        latest_pt = points[-1]
        remain_pct = latest_pt["remain_pct"]
        latest_progress = latest_pt["progress"]
    elif fallback_usage:
        remain_gb = max(0.0, as_float(fallback_usage.get("general_remain_gb")))
        used_gb = max(0.0, as_float(fallback_usage.get("general_used_mb")) / 1024.0)
        total_gb = remain_gb + used_gb
        latest_total_gb = total_gb if total_gb > 0 else None
        remain_pct = round(max(0.0, min(1.0, remain_gb / total_gb)) * 100.0, 1) if total_gb > 0 else 100.0
        latest_progress = elapsed_ratio
    else:
        remain_pct = None
        latest_progress = elapsed_ratio

    used_ratio = (100.0 - remain_pct) / 100.0 if remain_pct is not None else 0.0
    exhaust_at = None
    will_exhaust_early = False
    projected_end_remain_pct = None
    if remain_pct is not None:
        if remain_pct <= 0.0:
            will_exhaust_early = True
            projected_end_remain_pct = 0.0
        elif used_ratio > 0.0 and latest_progress > 0.0:
            exhaust_progress = latest_progress / used_ratio
            exhaust_ts = int(start_ts + exhaust_progress * span)
            exhaust_at = datetime.fromtimestamp(exhaust_ts, tz=BEIJING).strftime("%Y-%m-%d %H:%M")
            will_exhaust_early = exhaust_ts < end_ts
            projected_end_remain_pct = round(max(0.0, (1.0 - used_ratio / latest_progress) * 100.0), 1)
        else:
            projected_end_remain_pct = 100.0

    return {
        "month_start": month_start.strftime("%Y-%m-%d %H:%M"),
        "reset_at": month_end.strftime("%Y-%m-%d %H:%M"),
        "total_gb": None if latest_total_gb is None else round(latest_total_gb, 1),
        "elapsed_pct": round(elapsed_ratio * 100.0, 1),
        "ideal_remain_pct": ideal_remain_pct,
        "remain_pct": remain_pct,
        "will_exhaust_early": will_exhaust_early,
        "exhaust_at": exhaust_at,
        "projected_end_remain_pct": projected_end_remain_pct,
        "points": points,
    }


def build_unicom_section(log_store: Any, now: int | None = None) -> dict[str, Any]:
    now = now or int(time.time())
    day = 24 * 3600
    collected_at = datetime.fromtimestamp(now, tz=BEIJING)
    month_start, _ = _month_bounds(collected_at)
    month_start_ts = int(month_start.timestamp())

    fetch_rows = log_store.query(
        "metric: unicom-bill and event_type: fetch_log and stage: done",
        now - 7 * day,
        now + 60,
        limit=20,
    )
    latest_fetch = latest_row(fetch_rows)
    stale = True
    if latest_fetch:
        stale = now - int(latest_fetch.get("__time__") or 0) > 26 * 3600

    balance = latest_row(log_store.query("metric: unicom-bill and event_type: balance", now - 14 * day, now + 60, limit=20)) or {}
    usage_rows = log_store.query(
        "metric: unicom-bill and event_type: usage_snapshot",
        min(month_start_ts, now - 14 * day),
        now + 60,
        limit=200,
    )
    usage = latest_row(usage_rows) or {}
    packs = log_store.query("metric: unicom-bill and event_type: resource_pack", now - 3 * day, now + 60, limit=50)
    latest_packs: dict[str, dict[str, Any]] = {}
    for row in packs:
        key = f"{row.get('pack_name')}|{row.get('pack_item')}|{row.get('flow_type')}"
        prev = latest_packs.get(key)
        if prev is None or int(row.get("ingested_at") or 0) >= int(prev.get("ingested_at") or 0):
            latest_packs[key] = row

    forecast = forecast_from_usage(
        as_float(usage.get("general_remain_gb")),
        as_float(usage.get("general_used_mb")),
        collected_at,
    )
    cycle = build_monthly_curve(usage_rows, collected_at, fallback_usage=usage)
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

    pack_list = [
        {
            "pack_name": row.get("pack_name") or "",
            "pack_item": row.get("pack_item") or "",
            "flow_type": row.get("flow_type") or "",
            "total_mb": as_float(row.get("total_mb")),
            "used_mb": as_float(row.get("used_mb")),
            "remain_mb": as_float(row.get("remain_mb")),
            "used_percent": as_float(row.get("used_percent")),
            "end_date": row.get("end_date") or "",
            "unlimited": int(as_float(row.get("unlimited"))),
        }
        for row in latest_packs.values()
    ]
    type_order = {"general": 0, "exclusive": 1, "other": 2}
    pack_list.sort(key=lambda item: (type_order.get(item["flow_type"], 9), item["pack_item"] or item["pack_name"]))

    return {
        "fetch": fetch_status,
        "has_data": bool(balance or usage or pack_list),
        "phone_mask": balance.get("phone_mask") or usage.get("phone_mask") or "",
        "phone_tail": balance.get("phone_tail") or usage.get("phone_tail") or "",
        "card_role": usage.get("card_role") or balance.get("card_role") or "",
        "package_name": usage.get("package_name") or balance.get("package_name") or "",
        "balance_yuan": round(as_float(balance.get("balance_yuan")), 2),
        "real_fee_yuan": round(as_float(balance.get("real_fee_yuan")), 2),
        "carry_yuan": round(as_float(balance.get("carry_yuan")), 2),
        "owed_yuan": round(as_float(balance.get("owed_yuan")), 2),
        "general_remain_gb": round(as_float(usage.get("general_remain_gb")), 2),
        "general_used_mb": round(as_float(usage.get("general_used_mb")), 2),
        "exclusive_remain_gb": round(as_float(usage.get("exclusive_remain_gb")), 2),
        "voice_remain_min": round(as_float(usage.get("voice_remain_min")), 1),
        "voice_used_min": round(as_float(usage.get("voice_used_min")), 1),
        "sms_remain": round(as_float(usage.get("sms_remain")), 0),
        "sms_exceed": round(as_float(usage.get("sms_exceed")), 0),
        "flow_warn": int(as_float(usage.get("flow_warn"))),
        "source_updated_at": usage.get("source_updated_at") or "",
        "forecast": forecast,
        "cycle": cycle,
        "packs": pack_list,
    }
