from datetime import datetime, timedelta, timezone

from tokenplan_monitor.mapping import (
    classify_error,
    infer_cycle_bounds,
    records_from_snapshot,
    sanitize_error,
    snapshot_from_payloads,
)
from tokenplan_monitor.sls import build_index_config, merge_index_json

BEIJING = timezone(timedelta(hours=8))


def _sample_payloads():
    subscription = {
        "instanceCode": "sfm_tokenplansolo_public_cn-8f550lo8u0g",
        "specCode": "pro",
        "remainingDays": 26,
        "startTime": 1792849280000,  # 2026-10-24 21:41:20 CST
        "endTime": 1800806400000,  # 2027-01-25 00:00:00 CST
        "autoRenewFlag": False,
        "status": "VALID",
    }
    usage = {
        "per1MonthPercentage": 0.36191604185,
        "promoUsedCredits": 0.0,
        "promoTotalCredits": 0.0,
        "per1MonthUsedCredits": 72383.20837,
        "per1MonthTotalCredits": 200000.0,
        "per1MonthResetTime": 1800806400000,
    }
    addon_summary = {
        "remainingCredits": 36249.609144,
        "activeCount": 5,
        "totalCredits": 100000.0,
        "nearestExpireTime": 1799856000000,
    }
    addon_list = {
        "total": 5,
        "items": [
            {
                "addonTier": "extrabundle",
                "remainingCredits": 20000.0,
                "totalCredits": 20000.0,
                "orderId": "sfm_tokenplansoloaddon_public_cn-i8m53t0mr01",
                "remainingDays": 29,
                "startTime": 1798230773000,  # 2026-12-26 04:32:53 CST (in current cycle)
                "endTime": 1800979200000,
                "status": "ACTIVE",
            },
            {
                "addonTier": "extrabundle",
                "remainingCredits": 16249.609144,
                "totalCredits": 20000.0,
                "orderId": "sfm_tokenplansoloaddon_public_cn-il253lg1f02",
                "remainingDays": 25,
                "startTime": 1797877493000,  # 2026-12-22 02:24:53 CST (before cycle start)
                "endTime": 1800633600000,
                "status": "ACTIVE",
            },
            {
                "addonTier": "extrabundle",
                "remainingCredits": 0.0,
                "totalCredits": 20000.0,
                "orderId": "sfm_tokenplansoloaddon_public_cn-uvu53a4tb01",
                "remainingDays": 18,
                "startTime": 1797349730000,
                "endTime": 1800028800000,
                "status": "ACTIVE",
            },
        ],
    }
    billing = {
        "totalAmount": "7102.08",
        "groups": [
            {"key": "billing", "amount": "6195.81", "articleCodes": ["sfm_inference_public_cn"]},
            {
                "key": "subscription",
                "amount": "906.27",
                "articleCodes": ["sfm_tokenplansolo_public_cn", "sfm_tokenplansoloaddon_public_cn"],
            },
        ],
    }
    return subscription, usage, addon_summary, addon_list, billing


def test_snapshot_and_records_from_real_quanxi_payload():
    collected_at = datetime(2026, 12, 29, 18, 17, tzinfo=BEIJING)
    sub, usage, addon_summary, addon_list, billing = _sample_payloads()

    snap = snapshot_from_payloads(
        account_label="quanxi",
        subscription=sub,
        usage=usage,
        addon_summary=addon_summary,
        addon_list=addon_list,
        billing=billing,
        collected_at=collected_at,
    )

    assert snap["account_label"] == "quanxi"
    assert snap["plan_tier"] == "pro"
    assert snap["instance_tail"] == "lo8u0g"
    assert snap["plan_total_credits"] == 200000.0
    assert snap["plan_used_credits"] == 72383.21
    assert snap["plan_remain_credits"] == 127616.79
    assert snap["plan_used_percent"] == 36.19
    assert snap["addon_active_count"] == 5
    assert snap["addon_nonempty_count"] == 2
    assert snap["addon_remain_credits"] == 36249.61
    # Exhausted prior-cycle pack (0.0) excluded; current-cycle pack (20000) + carry-over (16249.61) included.
    assert snap["addon_cycle_credits"] == 36249.61
    assert snap["month_spend_yuan"] == 906.27
    assert snap["bill_month"] == "2026-12"

    expected_start = int(datetime(2026, 12, 25, 0, 0, tzinfo=BEIJING).timestamp())
    expected_end = int(datetime(2027, 1, 25, 0, 0, tzinfo=BEIJING).timestamp())
    assert snap["cycle_start"] == expected_start
    assert snap["cycle_end"] == expected_end

    records, counts = records_from_snapshot(snap, collected_at)
    assert counts == {"usage_written": 1, "addon_written": 3}
    assert len(records) == 4
    assert records[0]["metric"] == "aliyun-tokenplan"
    assert records[0]["event_type"] == "usage_snapshot"
    assert records[1]["event_type"] == "addon_pack"
    assert records[1]["addon_id_tail"] == "t0mr01"


def test_infer_cycle_bounds_clamps_month_end_and_new_subscription():
    collected_at = datetime(2027, 3, 15, 10, 0, tzinfo=BEIJING)
    march_31 = int(datetime(2027, 3, 31, 0, 0, tzinfo=BEIJING).timestamp())
    start_sec, end_sec = infer_cycle_bounds(
        {"startTime": int(datetime(2026, 1, 1, tzinfo=BEIJING).timestamp()) * 1000},
        {"per1MonthResetTime": march_31 * 1000},
        collected_at,
    )
    assert start_sec == int(datetime(2027, 2, 28, 0, 0, tzinfo=BEIJING).timestamp())
    assert end_sec == march_31

    # Brand new subscription started mid-month uses subscription startTime.
    mid_start = int(datetime(2027, 3, 10, 12, 0, tzinfo=BEIJING).timestamp())
    start_sec2, _ = infer_cycle_bounds(
        {"startTime": mid_start * 1000},
        {"per1MonthResetTime": march_31 * 1000},
        collected_at,
    )
    assert start_sec2 == mid_start


def test_sanitize_and_classify_errors():
    msg = "failed with LTAI5tAbCdEfGhIjKlMn and Bearer eyJhbGciOiJIUzI1NiJ9.payload and sk-sp-1234567890"
    cleaned = sanitize_error(msg)
    assert "LTAI5tAbCdEfGhIjKlMn" not in cleaned
    assert "eyJhbGciOiJIUzI1NiJ9" not in cleaned
    assert "sk-sp-1234567890" not in cleaned
    assert "LTAI***" in cleaned
    assert "Bearer ***" in cleaned
    assert "sk-***" in cleaned

    assert classify_error("BailianGateway.Team.NotAuthorised") == "login_expired"
    assert classify_error("请求超时") == "upstream_timeout"
    assert classify_error("写入 SLS 失败: timeout") == "sls_write_error"


def test_merge_index_json_is_additive():
    desired = build_index_config().to_json()
    existing = {"keys": {"balance_yuan": {"type": "double"}}}
    merged, changed = merge_index_json(existing, desired)
    assert changed is True
    assert "balance_yuan" in merged["keys"]
    assert "plan_remain_credits" in merged["keys"]
    merged2, changed2 = merge_index_json(merged, desired)
    assert changed2 is False
    assert merged2 == merged
