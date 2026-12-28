from datetime import datetime, timedelta, timezone

from home_monitor.mapping import (
    classify_error,
    daily_record,
    data_status,
    fetch_log_record,
    forecast_from_days,
    records_from_state,
    sanitize_error,
)
from home_monitor.sls import MemoryLogStore, logstore_name, merge_index_json
from home_monitor.timeutil import day_start_unix, month_start_unix

BEIJING = timezone(timedelta(hours=8))


SAMPLE_STATE = {
    "updated_at": "2026-12-28 01:46:00",
    "ok": True,
    "accounts": [
        {
            "name": "home",
            "phone_mask": "138****5678",
            "logged_in": True,
            "ok": True,
            "login_expired": False,
            "households": [
                {
                    "id": "aabbccddeeff0011",
                    "account": "home",
                    "name": "住宅",
                    "cons_no_tail": "292065",
                    "pro_no": "33",
                    "balance": 90.78,
                    "payable": 0,
                    "is_prepay": True,
                    "balance_mode": "balance",
                    "amt_time": "2026-12-28 01:40:00",
                    "avg_price": 0.4733,
                    "year_avg_price": 0.47,
                    "updated_at": "2026-12-28 01:46:00",
                    "days": [
                        {"date": "2026-12-24", "total": 27.6, "valley": 10, "flat": 10, "peak": 7.6, "tip": 0},
                        {"date": "2026-12-25", "total": 46.21, "valley": 12, "flat": 20, "peak": 14.21, "tip": 0},
                        {"date": "2026-12-26", "total": 0, "valley": 0, "flat": 0, "peak": 0, "tip": 0},
                    ],
                    "months": [{"ym": "2026-11", "fee": 106.97, "pq": 226}],
                    "last_month": {"ym": "2026-11", "fee": 106.97, "pq": 226},
                }
            ],
        }
    ],
}


def test_data_status_rules():
    today = datetime(2026, 12, 28, tzinfo=BEIJING)
    assert data_status("2026-12-25", 46.21, today) == "ready"
    assert data_status("2026-12-27", 0, today) == "pending"
    assert data_status("2026-12-20", 0, today) == "missing"


def test_daily_time_is_beijing_midnight():
    rec = daily_record(
        SAMPLE_STATE["accounts"][0]["households"][0],
        SAMPLE_STATE["accounts"][0],
        {"date": "2026-12-25", "total": 46.21},
        ingested_at=1,
        source_updated_at="2026-12-28 01:46:00",
        today=datetime(2026, 12, 28, tzinfo=BEIJING),
    )
    assert rec["__time__"] == day_start_unix("2026-12-25")
    assert rec["metric"] == "home-power"
    assert rec["data_status"] == "ready"
    assert rec["household_name"] == "户号尾号 292065"
    assert "住宅" not in rec["household_name"]


def test_records_from_state_and_sanitize():
    records, counts, errors = records_from_state(
        SAMPLE_STATE, collected_at=datetime(2026, 12, 28, 1, 46, tzinfo=BEIJING)
    )
    assert errors == []
    assert counts["household_count"] == 1
    assert counts["balance_written"] == 1
    assert counts["daily_written"] == 3
    assert counts["bill_written"] == 1
    assert all(r["metric"] == "home-power" for r in records)
    bill = [r for r in records if r["event_type"] == "monthly_bill"][0]
    assert bill["__time__"] == month_start_unix("2026-11")
    assert bill["avg_price"] == round(106.97 / 226, 4)
    text = sanitize_error("手机 13812345678 token=abc 户号 330123292065 登录已过期，请重新登录")
    assert "13812345678" not in text
    assert "330123292065" not in text
    assert classify_error("登录已过期，请重新登录", True) == "login_expired"


def test_forecast_fills_missing_days_with_zero():
    days = [
        {"usage_date": "2026-12-14", "usage_kwh": 15.58, "data_status": "ready"},
        {"usage_date": "2026-12-15", "usage_kwh": 53.46, "data_status": "ready"},
        {"usage_date": "2026-12-16", "usage_kwh": 0, "data_status": "missing"},
        {"usage_date": "2026-12-18", "usage_kwh": 39.96, "data_status": "ready"},
        {"usage_date": "2026-12-21", "usage_kwh": 15.44, "data_status": "ready"},
        {"usage_date": "2026-12-22", "usage_kwh": 51.9, "data_status": "ready"},
        {"usage_date": "2026-12-24", "usage_kwh": 27.6, "data_status": "ready"},
        {"usage_date": "2026-12-25", "usage_kwh": 46.21, "data_status": "ready"},
        {"usage_date": "2026-12-26", "usage_kwh": 0, "data_status": "pending"},
    ]
    result = forecast_from_days(90.78, days, 0.4733)
    assert [d["date"] for d in result["days"]] == [
        "2026-12-19",
        "2026-12-20",
        "2026-12-21",
        "2026-12-22",
        "2026-12-23",
        "2026-12-24",
        "2026-12-25",
    ]
    assert [d["kwh"] for d in result["days"]] == [0.0, 0.0, 15.44, 51.9, 0.0, 27.6, 46.21]
    assert result["avg_kwh"] == 20.16
    assert result["remain_days"] == 9.5


def test_empty_accounts_means_login_expired():
    records, counts, errors = records_from_state({"ok": True, "accounts": None})
    assert records == []
    assert counts["household_count"] == 0
    assert errors[0]["login_expired"] is True


def test_memory_store_roundtrip():
    store = MemoryLogStore()
    collected_ts = int(datetime(2026, 12, 28, 1, 46, tzinfo=BEIJING).timestamp())
    records, _, _ = records_from_state(
        SAMPLE_STATE, collected_at=datetime(2026, 12, 28, 1, 46, tzinfo=BEIJING)
    )
    store.put(records)
    now = collected_ts
    store.put(
        [
            fetch_log_record(
                run_id="abc",
                status="success",
                stage="done",
                ingested_at=collected_ts,
                household_count=1,
                balance_written=1,
                daily_written=3,
                bill_written=1,
            ),
            # Another metric in the same shared Logstore must not pollute power queries.
            {
                "metric": "unicom-bill",
                "event_type": "fetch_log",
                "stage": "done",
                "status": "failed",
                "error_message": "unicom error",
                "__time__": collected_ts + 60,
                "ingested_at": collected_ts + 60,
            },
            {
                "metric": "unicom-bill",
                "event_type": "balance",
                "household_id": "aabbccddeeff0011",
                "balance_yuan": 999.99,
                "__time__": collected_ts + 60,
                "ingested_at": collected_ts + 60,
            },
        ]
    )
    rows = store.query("metric: home-power and event_type: balance", now - 3600, now + 60)
    assert len(rows) == 1
    assert rows[0]["cons_no_tail"] == "292065"
    assert rows[0]["balance_yuan"] == 90.78


def test_shared_logstore_default_and_index_merge():
    assert logstore_name() == "home-monitor-metrics"
    existing = {"line": {"token": [" "]}, "keys": {"phone_id": {"type": "text"}, "metric": {"type": "text"}}}
    desired = {"line": {"token": [" "]}, "keys": {"metric": {"type": "text"}, "household_id": {"type": "text"}}}
    merged, changed = merge_index_json(existing, desired)
    assert changed is True
    assert set(merged["keys"]) == {"phone_id", "metric", "household_id"}
    _, changed_again = merge_index_json(merged, desired)
    assert changed_again is False
