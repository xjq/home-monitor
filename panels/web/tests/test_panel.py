from datetime import datetime, timedelta, timezone
import json

import dashboard_handler
from web_panel.aggregator import build_panel
from web_panel.sls import MemoryLogStore

BEIJING = timezone(timedelta(hours=8))


class FailingStore:
    def query(self, query: str, from_time: int, to_time: int, limit: int = 100):
        raise RuntimeError("LogStoreNotExist: home-monitor-unicom")


def _seed_stores():
    now = int(datetime(2026, 12, 28, 8, 5, tzinfo=BEIJING).timestamp())
    ts = int(datetime(2026, 12, 28, 8, 1, tzinfo=BEIJING).timestamp())

    shared_store = MemoryLogStore()
    shared_store.put(
        [
            {
                "metric": "home-power",
                "event_type": "balance",
                "__time__": ts,
                "ingested_at": ts,
                "household_id": "h292065",
                "cons_no_tail": "292065",
                "household_name": "户号尾号 292065",
                "balance_yuan": 90.78,
                "avg_price": 0.4733,
            },
            {
                "metric": "home-power",
                "event_type": "daily_usage",
                "__time__": int(datetime(2026, 12, 24, tzinfo=BEIJING).timestamp()),
                "ingested_at": ts,
                "household_id": "h292065",
                "cons_no_tail": "292065",
                "household_name": "户号尾号 292065",
                "usage_date": "2026-12-24",
                "usage_kwh": 27.6,
                "data_status": "ready",
            },
            {
                "metric": "home-power",
                "event_type": "daily_usage",
                "__time__": int(datetime(2026, 12, 25, tzinfo=BEIJING).timestamp()),
                "ingested_at": ts,
                "household_id": "h292065",
                "cons_no_tail": "292065",
                "household_name": "户号尾号 292065",
                "usage_date": "2026-12-25",
                "usage_kwh": 46.21,
                "data_status": "ready",
            },
            {
                "metric": "home-power",
                "event_type": "monthly_bill",
                "__time__": int(datetime(2026, 11, 1, tzinfo=BEIJING).timestamp()),
                "ingested_at": ts,
                "household_id": "h292065",
                "cons_no_tail": "292065",
                "household_name": "户号尾号 292065",
                "bill_month": "2026-11",
                "usage_kwh": 226,
                "fee_yuan": 106.97,
                "avg_price": 0.4733,
            },
            {
                "metric": "home-power",
                "event_type": "fetch_log",
                "stage": "done",
                "status": "success",
                "__time__": ts,
                "ingested_at": ts,
                "household_count": 1,
                "balance_written": 1,
                "daily_written": 2,
            },
            {
                "metric": "unicom-bill",
                "event_type": "balance",
                "__time__": ts,
                "ingested_at": ts,
                "phone_mask": "186****8046",
                "card_role": "vice",
                "package_name": "冰激凌5G-A套餐149元光速版（北京）",
                "balance_yuan": 284.80,
                "real_fee_yuan": 159.10,
                "carry_yuan": 443.90,
                "owed_yuan": 0,
            },
            {
                "metric": "unicom-bill",
                "event_type": "usage_snapshot",
                "__time__": ts,
                "ingested_at": ts,
                "phone_mask": "186****8046",
                "card_role": "vice",
                "package_name": "冰激凌5G-A套餐149元光速版（北京）",
                "general_remain_gb": 7.66,
                "general_used_mb": 101740.97,
                "exclusive_remain_gb": 100,
                "voice_remain_min": 945,
                "voice_used_min": 55,
                "sms_remain": 0,
                "sms_exceed": 1,
                "flow_warn": 1,
            },
            {
                "metric": "unicom-bill",
                "event_type": "resource_pack",
                "__time__": ts,
                "ingested_at": ts,
                "pack_name": "冰激凌套餐国内流量",
                "pack_item": "套内国内流量(50.00G)",
                "flow_type": "general",
                "total_mb": 58380.22,
                "used_mb": 50540.96,
                "remain_mb": 7839.26,
                "used_percent": 87,
                "unlimited": 0,
            },
            {
                "metric": "unicom-bill",
                "event_type": "fetch_log",
                "stage": "done",
                "status": "success",
                "__time__": ts,
                "ingested_at": ts,
            },
            {
                "metric": "aliyun-tokenplan",
                "event_type": "usage_snapshot",
                "__time__": ts,
                "ingested_at": ts,
                "account_label": "quanxi",
                "plan_tier": "pro",
                "instance_tail": "lo8u0g",
                "sub_status": "VALID",
                "auto_renew": 1,
                "cycle_start": int(datetime(2026, 12, 25, 0, 0, tzinfo=BEIJING).timestamp()),
                "cycle_end": int(datetime(2027, 1, 25, 0, 0, tzinfo=BEIJING).timestamp()),
                "plan_total_credits": 200000.0,
                "plan_used_credits": 72383.21,
                "plan_remain_credits": 127616.79,
                "plan_used_percent": 36.19,
                "promo_total_credits": 0.0,
                "promo_used_credits": 0.0,
                "addon_active_count": 5,
                "addon_nonempty_count": 2,
                "addon_total_credits": 100000.0,
                "addon_remain_credits": 36249.61,
                "addon_cycle_credits": 36249.61,
                "bill_month": "2026-12",
                "month_spend_yuan": 906.27,
            },
            {
                "metric": "aliyun-tokenplan",
                "event_type": "fetch_log",
                "stage": "done",
                "status": "success",
                "__time__": ts,
                "ingested_at": ts,
                "usage_written": 1,
                "addon_written": 5,
                "login_expired": 0,
            },
        ]
    )
    return shared_store, shared_store, shared_store, now


def test_build_panel_aggregates_power_and_unicom():
    power_store, unicom_store, tokenplan_store, now = _seed_stores()
    panel = build_panel(power_store, unicom_store, tokenplan_store, now=now)

    assert panel["power"]["fetch"]["status"] == "success"
    assert panel["power"]["fetch"]["stale"] is False
    assert len(panel["power"]["households"]) == 1
    hh = panel["power"]["households"][0]
    assert hh["cons_no_tail"] == "292065"
    assert hh["balance_yuan"] == 90.78
    assert hh["last_month"]["bill_month"] == "2026-11"
    assert hh["forecast"]["window_days"] == 30
    assert hh["forecast"]["total_kwh"] == 73.81
    assert hh["forecast"]["avg_kwh"] == 2.46
    assert len(hh["forecast"]["days"]) == 30
    assert hh["forecast"]["days"][0] == {"date": "2026-11-26", "kwh": 0.0}
    assert hh["forecast"]["days"][-3:] == [
        {"date": "2026-12-23", "kwh": 0.0},
        {"date": "2026-12-24", "kwh": 27.6},
        {"date": "2026-12-25", "kwh": 46.21},
    ]

    assert panel["unicom"]["fetch"]["status"] == "success"
    assert panel["unicom"]["has_data"] is True
    assert panel["unicom"]["balance_yuan"] == 284.80
    assert panel["unicom"]["general_remain_gb"] == 7.66
    assert panel["unicom"]["voice_remain_min"] == 945
    assert panel["unicom"]["voice_used_min"] == 55
    assert panel["unicom"]["forecast"]["remain_days"] == 2.2
    assert len(panel["unicom"]["packs"]) == 1
    cycle = panel["unicom"]["cycle"]
    assert cycle["reset_at"] == "2027-01-01 00:00"
    assert cycle["total_gb"] == 107.0
    assert cycle["remain_pct"] == 7.2
    assert cycle["will_exhaust_early"] is True
    assert cycle["points"][0]["progress"] == 0.0
    assert cycle["points"][0]["remain_pct"] == 100.0
    assert cycle["points"][-1]["remain_pct"] == 7.2

    tp = panel["tokenplan"]
    assert tp["fetch"]["status"] == "success"
    assert tp["has_data"] is True
    assert tp["account_label"] == "quanxi"
    assert tp["month_spend_yuan"] == 906.27
    tp_cycle = tp["cycle"]
    assert tp_cycle["reset_at"] == "2027-01-25 00:00"
    assert tp_cycle["pool_credits"] == 236249.61
    assert tp_cycle["addon_zone_credits"] == 36249.61
    assert tp_cycle["remain_credits"] == 163866.4
    assert tp_cycle["remain_pct"] == 69.4
    assert tp_cycle["will_exhaust_early"] is True
    assert tp_cycle["points"][0]["progress"] == 0.0
    assert tp_cycle["points"][-1]["remain_pct"] == 69.4


def test_tokenplan_cycle_handles_mid_cycle_addon_purchase_and_dipping_into_addons():
    from web_panel.tokenplan import build_tokenplan_cycle

    c_start = int(datetime(2026, 12, 25, 0, 0, tzinfo=BEIJING).timestamp())
    c_end = int(datetime(2027, 1, 25, 0, 0, tzinfo=BEIJING).timestamp())
    t1 = int(datetime(2026, 12, 30, 0, 0, tzinfo=BEIJING).timestamp())
    t2 = int(datetime(2027, 1, 5, 0, 0, tzinfo=BEIJING).timestamp())
    t3 = int(datetime(2027, 1, 10, 0, 0, tzinfo=BEIJING).timestamp())

    rows = [
        {
            "__time__": t1,
            "ingested_at": t1,
            "cycle_start": c_start,
            "cycle_end": c_end,
            "plan_total_credits": 200000.0,
            "plan_remain_credits": 120000.0,
            "addon_remain_credits": 20000.0,
            "addon_cycle_credits": 20000.0,
        },
        {
            "__time__": t2,
            "ingested_at": t2,
            "cycle_start": c_start,
            "cycle_end": c_end,
            "plan_total_credits": 200000.0,
            "plan_remain_credits": 0.0,
            "addon_remain_credits": 10000.0,
            "addon_cycle_credits": 20000.0,
        },
        # Bought another 20K addon mid-cycle (+20K jump from 10K -> 30K)
        {
            "__time__": t3,
            "ingested_at": t3,
            "cycle_start": c_start,
            "cycle_end": c_end,
            "plan_total_credits": 200000.0,
            "plan_remain_credits": 0.0,
            "addon_remain_credits": 30000.0,
            "addon_cycle_credits": 40000.0,
        },
    ]
    cycle = build_tokenplan_cycle(rows, datetime.fromtimestamp(t3, tz=BEIJING), rows[-1])
    assert cycle["pool_credits"] == 240000.0
    assert cycle["addon_zone_credits"] == 40000.0
    assert cycle["remain_credits"] == 30000.0
    assert cycle["remain_pct"] == 12.5
    assert cycle["will_exhaust_early"] is True


def test_unicom_monthly_curve_tracks_fast_and_slow_pace():
    from web_panel.unicom import build_monthly_curve

    collected_at = datetime(2026, 12, 16, 12, 0, tzinfo=BEIJING)  # halfway through Dec (15.5 / 31 = 50%)
    t1 = int(datetime(2026, 12, 6, 8, 0, tzinfo=BEIJING).timestamp())
    t2 = int(datetime(2026, 12, 16, 12, 0, tzinfo=BEIJING).timestamp())

    # Under budget: 70% remaining at 50% elapsed -> projected 40% left at month end.
    slow = build_monthly_curve(
        [
            {"__time__": t1, "ingested_at": t1, "general_remain_gb": 85.0, "general_used_mb": 15.0 * 1024},
            {"__time__": t2, "ingested_at": t2, "general_remain_gb": 70.0, "general_used_mb": 30.0 * 1024},
        ],
        collected_at,
    )
    assert slow["total_gb"] == 100.0
    assert slow["ideal_remain_pct"] == 50.0
    assert slow["remain_pct"] == 70.0
    assert slow["will_exhaust_early"] is False
    assert slow["projected_end_remain_pct"] == 40.0
    assert len(slow["points"]) == 3  # month start anchor + 2 snapshots

    # Over budget: 25% remaining at 50% elapsed -> will exhaust before reset.
    fast = build_monthly_curve(
        [
            {"__time__": t2, "ingested_at": t2, "general_remain_gb": 25.0, "general_used_mb": 75.0 * 1024},
        ],
        collected_at,
    )
    assert fast["remain_pct"] == 25.0
    assert fast["will_exhaust_early"] is True
    assert fast["exhaust_at"].startswith("2026-12-21")


def test_forecast_fills_missing_days_as_zero_and_skips_pending():
    from web_panel.power import forecast_from_days

    days = [
        {"usage_date": "2026-11-20", "usage_kwh": 99.0, "data_status": "ready"},
        {"usage_date": "2026-12-14", "usage_kwh": 15.58, "data_status": "ready"},
        {"usage_date": "2026-12-15", "usage_kwh": 53.46, "data_status": "ready"},
        {"usage_date": "2026-12-18", "usage_kwh": 39.96, "data_status": "ready"},
        {"usage_date": "2026-12-21", "usage_kwh": 15.44, "data_status": "ready"},
        {"usage_date": "2026-12-22", "usage_kwh": 51.9, "data_status": "ready"},
        {"usage_date": "2026-12-24", "usage_kwh": 27.6, "data_status": "ready"},
        {"usage_date": "2026-12-25", "usage_kwh": 46.21, "data_status": "ready"},
        {"usage_date": "2026-12-26", "usage_kwh": 0, "data_status": "pending"},
    ]
    result = forecast_from_days(90.78, days, 0.4733)
    assert result["window_days"] == 30
    assert len(result["days"]) == 30
    assert result["days"][0]["date"] == "2026-11-26"
    assert result["days"][-1]["date"] == "2026-12-25"
    assert sum(1 for d in result["days"] if d["kwh"] == 0.0) == 23
    assert result["total_kwh"] == 250.15
    assert result["avg_kwh"] == 8.34
    assert result["remain_days"] == 23.0


def test_build_panel_isolates_store_failure():
    power_store, _, tokenplan_store, now = _seed_stores()
    panel = build_panel(power_store, FailingStore(), tokenplan_store, now=now)

    assert panel["power"]["fetch"]["status"] == "success"
    assert len(panel["power"]["households"]) == 1
    assert panel["unicom"]["fetch"]["status"] == "error"
    assert "LogStoreNotExist" in panel["unicom"]["fetch"]["error_message"]
    assert panel["unicom"]["has_data"] is False
    assert panel["tokenplan"]["fetch"]["status"] == "success"
    assert panel["tokenplan"]["has_data"] is True


def test_handler_is_read_only_and_serves_public_static():
    original_token = dashboard_handler.TOKEN
    dashboard_handler.TOKEN = "secret-token"
    try:
        # Public static assets load without token (required for HTTP custom domain).
        js_resp = dashboard_handler.handler(
            {"requestContext": {"http": {"path": "/app.js", "method": "GET"}}},
            None,
        )
        assert js_resp["statusCode"] == 200

        # HTML requires token.
        unauth = dashboard_handler.handler(
            {"requestContext": {"http": {"path": "/", "method": "GET"}}},
            None,
        )
        assert unauth["statusCode"] == 401

        # POST is rejected (read-only panel).
        post_resp = dashboard_handler.handler(
            {
                "requestContext": {"http": {"path": "/api/login/sms", "method": "POST"}},
                "queryParameters": {"token": "secret-token"},
            },
            None,
        )
        assert post_resp["statusCode"] == 405

        # Healthz works without token.
        health = dashboard_handler.handler(
            {"requestContext": {"http": {"path": "/healthz", "method": "GET"}}},
            None,
        )
        assert health["statusCode"] == 200
        assert json.loads(health["body"])["ok"] is True
    finally:
        dashboard_handler.TOKEN = original_token
