from __future__ import annotations

import os
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from unicom_monitor.client import UnicomClient, UnicomError
from unicom_monitor.mapping import (
    classify_error,
    fetch_log_record,
    records_from_snapshot,
    sanitize_error,
    snapshot_from_payloads,
)
from unicom_monitor.store_factory import make_log_store, make_state_store
from unicom_monitor.timeutil import now_beijing, unix_seconds


def collect_once(context: Any | None = None, client_factory=UnicomClient) -> dict[str, Any]:
    started = time.time()
    run_id = uuid.uuid4().hex[:16]
    collected_at = now_beijing()
    ingested_at = unix_seconds(collected_at)
    log_store = make_log_store(context)
    state_store = make_state_store(context)
    data_dir = Path(tempfile.mkdtemp(prefix="unicom-data-"))
    os.chmod(data_dir, 0o700)

    def write_logs(records: list[dict[str, Any]]) -> None:
        if records:
            log_store.put(records)

    write_logs([fetch_log_record(run_id=run_id, status="success", stage="start", ingested_at=ingested_at)])

    status = "failed"
    error_code = ""
    error_message = ""
    login_expired = 0
    billing_hold = 0
    counts = {"balance_written": 0, "usage_written": 0, "pack_written": 0}
    snapshot: dict[str, Any] = {}

    try:
        state_store.download(data_dir)
        client = client_factory.load(data_dir)
        if client is None or not client.token_online:
            raise UnicomError("登录已过期，请重新登录")
        if not client.keep_alive():
            raise UnicomError("登录已过期，请重新登录")
        balance = client.fetch_balance()
        usage = client.fetch_usage()
        plan = client.fetch_plan()
        overview = client.fetch_overview()
        snapshot = snapshot_from_payloads(
            phone=client.phone,
            balance=balance,
            usage=usage,
            plan=plan,
            overview=overview,
        )
        billing_hold = int(snapshot.get("billing_hold") or 0)
        records, counts = records_from_snapshot(snapshot, collected_at)
        try:
            log_store.put(records)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"写入 SLS 失败: {exc}") from exc
        client.save(data_dir)
        state_store.upload(data_dir)
        status = "success"
        if billing_hold:
            error_code = "billing_hold"
            error_message = "出账期暂不提供余额"
    except Exception as exc:  # noqa: BLE001
        status = "failed"
        error_message = sanitize_error(str(exc))
        error_code = classify_error(str(exc), "登录" in str(exc))
        login_expired = 1 if error_code == "login_expired" else 0
        try:
            state_store.upload(data_dir)
        except Exception:
            pass

    duration_ms = int((time.time() - started) * 1000)
    done = fetch_log_record(
        run_id=run_id,
        status=status,
        stage="done",
        ingested_at=unix_seconds(now_beijing()),
        snapshot=snapshot,
        balance_written=counts["balance_written"],
        usage_written=counts["usage_written"],
        pack_written=counts["pack_written"],
        duration_ms=duration_ms,
        error_code=error_code,
        error_message=error_message,
        login_expired=login_expired,
        billing_hold=billing_hold,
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
        "billing_hold": billing_hold,
    }
