from datetime import datetime, timedelta, timezone

from unicom_monitor.mapping import (
    classify_error,
    forecast_from_usage,
    records_from_snapshot,
    sanitize_error,
    snapshot_from_payloads,
)
from unicom_monitor.panel import build_panel
from unicom_monitor.sls import MemoryLogStore, logstore_name, merge_index_json

BEIJING = timezone(timedelta(hours=8))

SAMPLE_BALANCE = {
    "curntbalancecust": "284.80",
    "realfeecustnew": "159.10",
    "carryForwardFromLastMonth": "443.90",
    "allbowefeecust": "0.00",
}
SAMPLE_USAGE = {
    "businessType": "ViceCard",
    "packageName": "冰激凌5G-A套餐149元光速版（北京）",
    "canUseFlowAll": "7.66",
    "allUserFlow": "101740.97",
    "canUseValueAll": "945",
    "canUseSmsAll": "0",
    "smsExceed": 1,
    "voiceHeadUsed": 55,
    "time": "2026-12-28 03:31:18",
    "resources": [
        {
            "type": "flow",
            "details": [
                {
                    "feePolicyName": "冰激凌套餐国内流量",
                    "addUpItemName": "套内国内流量(50.00G)",
                    "flowType": "1",
                    "total": "58380.22",
                    "use": "50540.96",
                    "remain": "7839.26",
                    "usedPercent": "87",
                    "limited": "0",
                },
                {
                    "feePolicyName": "联通云盘专属定向流量-100GB",
                    "addUpItemName": "套餐内专享免费流量(100.00G)",
                    "flowType": "2",
                    "total": "102400.00",
                    "use": "0.00",
                    "remain": "102400.00",
                    "usedPercent": "0",
                    "limited": "0",
                },
            ],
        },
        {"type": "Voice", "remainResource": "945", "userResource": "55"},
        {"type": "smsList", "remainResource": "0", "userResource": "1"},
    ],
}


def test_snapshot_and_records_hide_full_phone() -> None:
    snapshot = snapshot_from_payloads(
        phone="18600008046",
        balance=SAMPLE_BALANCE,
        usage=SAMPLE_USAGE,
        overview={"flowResource": {"isWarn": "1"}},
    )
    assert snapshot["card_role"] == "ViceCard"
    assert snapshot["general_remain_gb"] == 7.66
    assert snapshot["exclusive_remain_gb"] == 100
    records, counts = records_from_snapshot(snapshot, datetime(2026, 12, 28, 3, 31, tzinfo=BEIJING))
    assert counts == {"balance_written": 1, "usage_written": 1, "pack_written": 2}
    assert all(r["metric"] == "unicom-bill" for r in records)
    dumped = str(records)
    assert "18600008046" not in dumped
    assert records[0]["phone_mask"] == "186****8046"
    assert records[0]["event_type"] == "balance"
    assert records[1]["event_type"] == "usage_snapshot"


def test_forecast_uses_month_to_date_average() -> None:
    forecast = forecast_from_usage(7.66, 101740.97, datetime(2026, 12, 28, 3, 31, tzinfo=BEIJING))
    assert forecast["day_of_month"] == 28
    assert forecast["remain_days"] == 2.2


def test_panel_reads_latest_snapshot_and_isolates_other_metrics() -> None:
    snapshot = snapshot_from_payloads(phone="18600008046", balance=SAMPLE_BALANCE, usage=SAMPLE_USAGE)
    store = MemoryLogStore()
    collected_ts = int(datetime(2026, 12, 28, 3, 31, tzinfo=BEIJING).timestamp())
    records, counts = records_from_snapshot(snapshot, datetime(2026, 12, 28, 3, 31, tzinfo=BEIJING))
    store.put(records)
    from unicom_monitor.mapping import fetch_log_record

    store.put(
        [
            fetch_log_record(
                run_id="t1",
                status="success",
                stage="done",
                ingested_at=collected_ts,
                snapshot=snapshot,
                **counts,
            ),
            # Another metric in the same shared Logstore must not pollute unicom panel.
            {
                "metric": "home-power",
                "event_type": "fetch_log",
                "stage": "done",
                "status": "failed",
                "error_message": "power error",
                "__time__": collected_ts + 60,
                "ingested_at": collected_ts + 60,
            },
            {
                "metric": "home-power",
                "event_type": "balance",
                "balance_yuan": 12.34,
                "__time__": collected_ts + 60,
                "ingested_at": collected_ts + 60,
            },
        ]
    )
    panel = build_panel(store, now=int(datetime(2026, 12, 28, 4, 0, tzinfo=BEIJING).timestamp()))
    assert panel["balance_yuan"] == 284.80
    assert panel["general_remain_gb"] == 7.66
    assert panel["fetch"]["status"] == "success"
    assert len(panel["packs"]) == 2


def test_shared_logstore_default_and_index_merge() -> None:
    assert logstore_name() == "home-monitor-metrics"
    existing = {"line": {"token": [" "]}, "keys": {"household_id": {"type": "text"}, "metric": {"type": "text"}}}
    desired = {"line": {"token": [" "]}, "keys": {"metric": {"type": "text"}, "phone_id": {"type": "text"}}}
    merged, changed = merge_index_json(existing, desired)
    assert changed is True
    assert set(merged["keys"]) == {"household_id", "metric", "phone_id"}
    _, changed_again = merge_index_json(merged, desired)
    assert changed_again is False


def test_sanitize_and_classify() -> None:
    assert "186****8046" in sanitize_error("号码 18600008046 登录已过期")
    assert classify_error("登录已过期，请重新登录") == "login_expired"
    assert classify_error("请完成安全验证") == "captcha_required"
