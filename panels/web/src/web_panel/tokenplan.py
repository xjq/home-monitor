from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from web_panel.power import as_float
from web_panel.timeutil import BEIJING, now_beijing
from web_panel.unicom import latest_row


def build_tokenplan_cycle(
    usage_rows: list[dict[str, Any]],
    collected_at: datetime,
    latest_usage: dict[str, Any],
) -> dict[str, Any]:
    cycle_start = int(as_float(latest_usage.get("cycle_start")))
    cycle_end = int(as_float(latest_usage.get("cycle_end")))
    if cycle_start <= 0 or cycle_end <= cycle_start:
        # Fallback to current Beijing month bounds.
        start_dt = datetime(collected_at.year, collected_at.month, 1, 0, 0, tzinfo=BEIJING)
        next_y = collected_at.year + (1 if collected_at.month == 12 else 0)
        next_m = 1 if collected_at.month == 12 else collected_at.month + 1
        end_dt = datetime(next_y, next_m, 1, 0, 0, tzinfo=BEIJING)
        cycle_start = int(start_dt.timestamp())
        cycle_end = int(end_dt.timestamp())

    start_dt = datetime.fromtimestamp(cycle_start, tz=BEIJING)
    end_dt = datetime.fromtimestamp(cycle_end, tz=BEIJING)
    span = max(float(cycle_end - cycle_start), 1.0)
    elapsed_ratio = max(0.0, min(1.0, (collected_at.timestamp() - cycle_start) / span))
    ideal_remain_pct = round((1.0 - elapsed_ratio) * 100.0, 1)

    in_cycle: list[tuple[int, int, dict[str, Any]]] = []
    for row in usage_rows:
        ts = int(row.get("__time__") or 0)
        if cycle_start <= ts <= cycle_end:
            in_cycle.append((ts, int(row.get("ingested_at") or 0), row))
    in_cycle.sort(key=lambda item: (item[0], item[1]))

    deduped: list[tuple[int, dict[str, Any]]] = []
    for ts, _, row in in_cycle:
        if deduped and deduped[-1][0] == ts:
            deduped[-1] = (ts, row)
        else:
            deduped.append((ts, row))

    if not deduped and latest_usage:
        ts = int(latest_usage.get("__time__") or collected_at.timestamp())
        deduped = [(ts, latest_usage)]

    def _plan_total(row: dict[str, Any]) -> float:
        return max(0.0, as_float(row.get("plan_total_credits"))) + max(0.0, as_float(row.get("promo_total_credits")))

    def _plan_remain(row: dict[str, Any]) -> float:
        p_rem = max(0.0, as_float(row.get("plan_remain_credits")))
        promo_rem = max(0.0, as_float(row.get("promo_total_credits")) - as_float(row.get("promo_used_credits")))
        return p_rem + promo_rem

    def _addon_remain(row: dict[str, Any]) -> float:
        return max(0.0, as_float(row.get("addon_remain_credits")))

    # Compute effective cycle pool across snapshots:
    # Start from the first snapshot's plan_total + effective addon capacity entering this cycle,
    # and lift the pool if addon_remain increases mid-cycle (user bought another addon pack).
    first_row = deduped[0][1]
    base_addon_pool = max(as_float(first_row.get("addon_cycle_credits")), _addon_remain(first_row))
    addon_pool = base_addon_pool
    prev_addon_remain = _addon_remain(first_row)
    for _, row in deduped[1:]:
        cur_addon = _addon_remain(row)
        if cur_addon > prev_addon_remain:
            addon_pool += cur_addon - prev_addon_remain
        prev_addon_remain = cur_addon

    latest_plan_total = _plan_total(deduped[-1][1])
    pool_credits = latest_plan_total + addon_pool
    for _, row in deduped:
        rem = _plan_remain(row) + _addon_remain(row)
        if rem > pool_credits:
            pool_credits = rem

    addon_zone_credits = max(0.0, min(pool_credits, pool_credits - latest_plan_total))
    addon_zone_pct = round((addon_zone_credits / pool_credits) * 100.0, 2) if pool_credits > 0 else 0.0

    points: list[dict[str, Any]] = []
    for ts, row in deduped:
        p_rem = _plan_remain(row)
        a_rem = _addon_remain(row)
        total_rem = p_rem + a_rem
        remain_pct = round(max(0.0, min(100.0, (total_rem / pool_credits) * 100.0)), 1) if pool_credits > 0 else 0.0
        progress = max(0.0, min(1.0, (ts - cycle_start) / span))
        points.append(
            {
                "time": ts,
                "progress": round(progress, 4),
                "remain_pct": remain_pct,
                "remain_credits": round(total_rem, 2),
                "plan_remain_credits": round(p_rem, 2),
                "addon_remain_credits": round(a_rem, 2),
            }
        )

    if points and points[0]["progress"] > 0.0:
        points.insert(
            0,
            {
                "time": cycle_start,
                "progress": 0.0,
                "remain_pct": 100.0,
                "remain_credits": round(pool_credits, 2),
                "plan_remain_credits": round(latest_plan_total, 2),
                "addon_remain_credits": round(addon_zone_credits, 2),
            },
        )

    latest_pt = points[-1] if points else None
    remain_pct = latest_pt["remain_pct"] if latest_pt else None
    latest_progress = latest_pt["progress"] if latest_pt else elapsed_ratio
    total_remain_credits = latest_pt["remain_credits"] if latest_pt else 0.0

    used_ratio = (100.0 - remain_pct) / 100.0 if remain_pct is not None else 0.0
    exhaust_at = None
    exhaust_progress = None
    will_exhaust_early = False
    projected_end_remain_pct = None
    if remain_pct is not None:
        if remain_pct <= 0.0:
            will_exhaust_early = True
            projected_end_remain_pct = 0.0
            exhaust_progress = latest_progress
        elif used_ratio > 0.0 and latest_progress > 0.0:
            raw_exhaust_progress = latest_progress / used_ratio
            exhaust_ts = int(cycle_start + raw_exhaust_progress * span)
            exhaust_at = datetime.fromtimestamp(exhaust_ts, tz=BEIJING).strftime("%Y-%m-%d %H:%M")
            will_exhaust_early = exhaust_ts < cycle_end
            if will_exhaust_early:
                exhaust_progress = round(max(latest_progress, min(1.0, raw_exhaust_progress)), 4)
            projected_end_remain_pct = round(max(0.0, (1.0 - used_ratio / latest_progress) * 100.0), 1)
        else:
            projected_end_remain_pct = 100.0

    return {
        "cycle_start": start_dt.strftime("%Y-%m-%d %H:%M"),
        "reset_at": end_dt.strftime("%Y-%m-%d %H:%M"),
        "pool_credits": round(pool_credits, 2),
        "plan_total_credits": round(latest_plan_total, 2),
        "addon_zone_credits": round(addon_zone_credits, 2),
        "addon_zone_pct": addon_zone_pct,
        "remain_credits": round(total_remain_credits, 2),
        "elapsed_pct": round(elapsed_ratio * 100.0, 1),
        "ideal_remain_pct": ideal_remain_pct,
        "remain_pct": remain_pct,
        "will_exhaust_early": will_exhaust_early,
        "exhaust_at": exhaust_at,
        "exhaust_progress": exhaust_progress,
        "projected_end_remain_pct": projected_end_remain_pct,
        "points": points,
    }


def build_tokenplan_section(log_store: Any, now: int | None = None) -> dict[str, Any]:
    now = now or int(time.time())
    day = 24 * 3600
    collected_at = datetime.fromtimestamp(now, tz=BEIJING)

    fetch_rows = log_store.query(
        "metric: aliyun-tokenplan and event_type: fetch_log and stage: done",
        now - 7 * day,
        now + 60,
        limit=20,
    )
    latest_fetch = latest_row(fetch_rows)
    stale = True
    if latest_fetch:
        stale = now - int(latest_fetch.get("__time__") or 0) > 26 * 3600

    usage_rows = log_store.query(
        "metric: aliyun-tokenplan and event_type: usage_snapshot",
        now - 35 * day,
        now + 60,
        limit=800,
    )
    usage = latest_row(usage_rows) or {}

    fetch_status = None
    if latest_fetch:
        fetch_status = {
            "status": latest_fetch.get("status"),
            "error_code": latest_fetch.get("error_code") or "",
            "error_message": latest_fetch.get("error_message") or "",
            "login_expired": int(as_float(latest_fetch.get("login_expired"))),
            "time": int(latest_fetch.get("__time__") or 0),
            "stale": stale,
        }
    elif stale:
        fetch_status = {"status": "missing", "error_message": "今日取数未执行", "stale": True, "time": 0}

    if not usage:
        return {
            "fetch": fetch_status,
            "has_data": False,
            "account_label": "",
            "plan_tier": "",
            "month_spend_yuan": 0.0,
            "bill_month": "",
            "plan_remain_credits": 0.0,
            "addon_remain_credits": 0.0,
            "addon_nonempty_count": 0,
            "cycle": {},
        }

    cycle = build_tokenplan_cycle(usage_rows, collected_at, usage)
    return {
        "fetch": fetch_status,
        "has_data": True,
        "account_label": usage.get("account_label") or "quanxi",
        "plan_tier": usage.get("plan_tier") or "",
        "instance_tail": usage.get("instance_tail") or "",
        "sub_status": usage.get("sub_status") or "",
        "plan_total_credits": round(as_float(usage.get("plan_total_credits")), 2),
        "plan_used_credits": round(as_float(usage.get("plan_used_credits")), 2),
        "plan_remain_credits": round(as_float(usage.get("plan_remain_credits")), 2),
        "addon_active_count": int(as_float(usage.get("addon_active_count"))),
        "addon_nonempty_count": int(as_float(usage.get("addon_nonempty_count"))),
        "addon_remain_credits": round(as_float(usage.get("addon_remain_credits")), 2),
        "bill_month": usage.get("bill_month") or collected_at.strftime("%Y-%m"),
        "month_spend_yuan": round(as_float(usage.get("month_spend_yuan")), 2),
        "cycle": cycle,
    }
