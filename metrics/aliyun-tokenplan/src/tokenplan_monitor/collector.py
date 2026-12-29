from __future__ import annotations

import os
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from tokenplan_monitor.client import TokenPlanClient, TokenPlanError
from tokenplan_monitor.mapping import (
    classify_error,
    fetch_log_record,
    records_from_snapshot,
    sanitize_error,
    snapshot_from_payloads,
)
from tokenplan_monitor.store_factory import make_log_store, make_state_store
from tokenplan_monitor.timeutil import now_beijing, unix_seconds


def collect_once(context: Any | None = None, client_factory=TokenPlanClient) -> dict[str, Any]:
    started = time.time()
    run_id = uuid.uuid4().hex[:16]
    collected_at = now_beijing()
    ingested_at = unix_seconds(collected_at)
    log_store = make_log_store(context)
    state_store = make_state_store(context)
    data_dir = Path(tempfile.mkdtemp(prefix="tokenplan-data-"))
    os.chmod(data_dir, 0o700)

    def write_logs(records: list[dict[str, Any]]) -> None:
        if records:
            log_store.put(records)

    write_logs([fetch_log_record(run_id=run_id, status="success", stage="start", ingested_at=ingested_at)])

    status = "failed"
    error_code = ""
    error_message = ""
    login_expired = 0
    counts = {"usage_written": 0, "addon_written": 0}
    snapshot: dict[str, Any] = {}

    try:
        state_store.download(data_dir)
        client = client_factory.load(data_dir)
        if client is None:
            raise TokenPlanError(
                "缺少 TokenPlan 凭据，请运行 scripts/login.py 同步凭据到 OSS",
                auth_error=True,
                error_code="login_expired",
            )
        subscription = client.fetch_subscription()
        usage = client.fetch_usage()
        addon_summary = client.fetch_addon_summary()
        addon_list = client.fetch_addon_list()

        bill_month = collected_at.strftime("%Y-%m")
        billing: dict[str, Any] | None = None
        billing_warning = ""
        try:
            billing = client.fetch_billing_overview(bill_month)
        except Exception as exc:  # noqa: BLE001
            billing_warning = sanitize_error(str(exc))

        snapshot = snapshot_from_payloads(
            account_label=client.account_label,
            subscription=subscription,
            usage=usage,
            addon_summary=addon_summary,
            addon_list=addon_list,
            billing=billing,
            collected_at=collected_at,
        )
        records, counts = records_from_snapshot(snapshot, collected_at)
        try:
            log_store.put(records)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"写入 SLS 失败: {exc}") from exc

        status = "partial" if billing_warning else "success"
        if billing_warning:
            error_code = "upstream_error"
            error_message = f"账单接口异常（已写入额度数据）: {billing_warning}"
    except Exception as exc:  # noqa: BLE001
        status = "failed"
        error_message = sanitize_error(str(exc))
        explicit_code = getattr(exc, "error_code", "")
        auth_error = bool(getattr(exc, "auth_error", False))
        error_code = classify_error(str(exc), explicit_code=explicit_code, auth_error=auth_error)
        login_expired = 1 if error_code == "login_expired" else 0

    duration_ms = int((time.time() - started) * 1000)
    done = fetch_log_record(
        run_id=run_id,
        status=status,
        stage="done",
        ingested_at=unix_seconds(now_beijing()),
        snapshot=snapshot,
        usage_written=counts["usage_written"],
        addon_written=counts["addon_written"],
        duration_ms=duration_ms,
        error_code=error_code,
        error_message=error_message,
        login_expired=login_expired,
    )
    try:
        write_logs([done])
    except Exception as exc:  # noqa: BLE001
        print(f"fetch_log write failed: {sanitize_error(str(exc))}")
        print(done)

    return {
        "run_id": run_id,
        "status": status,
        "error_code": error_code,
        "error_message": error_message,
        "duration_ms": duration_ms,
        **counts,
        "login_expired": login_expired,
    }
