import datetime as dt
import os
from pathlib import Path

from tokenplan_monitor.client import TokenPlanClient, sign_acs3_headers
from tokenplan_monitor.collector import collect_once


def test_sign_acs3_headers_is_deterministic():
    now = dt.datetime(2026, 12, 29, 10, 0, 0, tzinfo=dt.timezone.utc)
    h1 = sign_acs3_headers(
        access_key_id="LTAI5tTestKeyId",
        access_key_secret="test-secret-value",
        host="modelstudio.cn-beijing.aliyuncs.com",
        method="POST",
        path="/modelstudio/cli/generateAccessToken",
        action="GenerateCLIAccessToken",
        version="2026-02-10",
        now_utc=now,
        nonce="fixednonce1234",
    )
    h2 = sign_acs3_headers(
        access_key_id="LTAI5tTestKeyId",
        access_key_secret="test-secret-value",
        host="modelstudio.cn-beijing.aliyuncs.com",
        method="POST",
        path="/modelstudio/cli/generateAccessToken",
        action="GenerateCLIAccessToken",
        version="2026-02-10",
        now_utc=now,
        nonce="fixednonce1234",
    )
    assert h1 == h2
    assert h1["Authorization"].startswith("ACS3-HMAC-SHA256 Credential=LTAI5tTestKeyId,SignedHeaders=")
    assert h1["x-acs-date"] == "2026-12-29T10:00:00Z"


def test_client_save_and_load_roundtrip(tmp_path: Path):
    client = TokenPlanClient("LTAI5tTestKeyId", "test-secret", region="cn-beijing", account_label="quanxi")
    client.save(tmp_path)
    loaded = TokenPlanClient.load(tmp_path)
    assert loaded is not None
    assert loaded.access_key_id == "LTAI5tTestKeyId"
    assert loaded.access_key_secret == "test-secret"
    assert loaded.account_label == "quanxi"
    assert loaded.region == "cn-beijing"


def test_collect_once_writes_usage_and_fetch_log(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("HOME_MONITOR_MEMORY", "1")
    monkeypatch.setenv("LOCAL_STATE_DIR", str(tmp_path / "state"))

    class FakeClient:
        account_label = "quanxi"

        @classmethod
        def load(cls, data_dir):
            return cls()

        def fetch_subscription(self):
            return {
                "instanceCode": "sfm_tokenplansolo_public_cn-8f550lo8u0g",
                "specCode": "pro",
                "startTime": 1792849280000,
                "endTime": 1800806400000,
                "autoRenewFlag": True,
                "status": "VALID",
            }

        def fetch_usage(self):
            return {
                "per1MonthPercentage": 0.36,
                "per1MonthUsedCredits": 72000.0,
                "per1MonthTotalCredits": 200000.0,
                "per1MonthResetTime": 1800806400000,
            }

        def fetch_addon_summary(self):
            return {"remainingCredits": 36000.0, "activeCount": 2, "totalCredits": 40000.0, "nearestExpireTime": 1800633600000}

        def fetch_addon_list(self):
            return {
                "items": [
                    {
                        "orderId": "sfm_tokenplansoloaddon_public_cn-abc123",
                        "addonTier": "extrabundle",
                        "totalCredits": 20000.0,
                        "remainingCredits": 20000.0,
                        "startTime": 1798230773000,
                        "endTime": 1800979200000,
                        "remainingDays": 29,
                        "status": "ACTIVE",
                    }
                ]
            }

        def fetch_billing_overview(self, bill_month):
            return {"groups": [{"key": "subscription", "amount": "906.27", "articleCodes": ["sfm_tokenplansolo_public_cn"]}]}

    result = collect_once(client_factory=FakeClient)
    assert result["status"] == "success"
    assert result["usage_written"] == 1
    assert result["addon_written"] == 1
    assert result["login_expired"] == 0


def test_collect_once_handles_missing_credentials(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("HOME_MONITOR_MEMORY", "1")
    monkeypatch.setenv("LOCAL_STATE_DIR", str(tmp_path / "empty-state"))
    os.makedirs(tmp_path / "empty-state", exist_ok=True)
    result = collect_once()
    assert result["status"] == "failed"
    assert result["error_code"] == "login_expired"
    assert result["login_expired"] == 1
