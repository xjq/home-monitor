from __future__ import annotations

import os
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from home_monitor.mapping import (
    classify_error,
    fetch_log_record,
    household_id_of,
    records_from_state,
    sanitize_error,
)
from home_monitor.sgcc_runtime import SgccRuntime, SgccRuntimeError
from home_monitor.store_factory import make_log_store, make_state_store
from home_monitor.timeutil import now_beijing, unix_seconds


def collect_once(context: Any | None = None, runtime_factory=SgccRuntime) -> dict[str, Any]:
    started = time.time()
    run_id = uuid.uuid4().hex[:16]
    collected_at = now_beijing()
    ingested_at = unix_seconds(collected_at)
    log_store = make_log_store(context)
    state_store = make_state_store(context)
    data_dir = Path(tempfile.mkdtemp(prefix="sgcc-data-"))
    os.chmod(data_dir, 0o700)

    def write_logs(records: list[dict[str, Any]]) -> None:
        if records:
            log_store.put(records)

    write_logs(
        [
            fetch_log_record(
                run_id=run_id,
                status="success",
                stage="start",
                ingested_at=ingested_at,
            )
        ]
    )

    status = "failed"
    error_code = ""
    error_message = ""
    login_expired = 0
    counts = {"household_count": 0, "balance_written": 0, "daily_written": 0, "bill_written": 0}
    household_errors: list[dict[str, Any]] = []

    try:
        state_store.download(data_dir)
        with runtime_factory(data_dir) as runtime:
            state = runtime.state()
            history_daily: dict[str, list[dict[str, Any]]] = {}
            history_monthly: dict[str, list[dict[str, Any]]] = {}
            for account in state.get("accounts") or []:
                for household in account.get("households") or []:
                    hid = household_id_of(household)
                    history_daily[hid] = runtime.history_daily(hid, days=30)
                    history_monthly[hid] = runtime.history_monthly(hid)
            records, counts, household_errors = records_from_state(
                state,
                history_daily=history_daily,
                history_monthly=history_monthly,
                collected_at=collected_at,
            )
            if records:
                try:
                    log_store.put(records)
                except Exception as exc:  # noqa: BLE001
                    raise RuntimeError(f"写入 SLS 失败: {exc}") from exc
            state_store.upload(data_dir)

        login_needed = any(item.get("login_expired") for item in household_errors) or (
            counts["household_count"] == 0
        )
        if login_needed and counts["balance_written"] == 0:
            status = "failed"
            login_expired = 1
            error_code = "login_expired"
            error_message = "登录已过期，请重新登录"
        elif household_errors and counts["balance_written"] > 0:
            status = "partial"
            error_code = classify_error(household_errors[0]["error"], household_errors[0]["login_expired"])
            error_message = household_errors[0]["error"]
            login_expired = 1 if household_errors[0]["login_expired"] else 0
        elif household_errors:
            status = "failed"
            error_code = classify_error(household_errors[0]["error"], household_errors[0]["login_expired"])
            error_message = household_errors[0]["error"]
            login_expired = 1 if household_errors[0]["login_expired"] else 0
        else:
            status = "success"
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
        household_count=counts["household_count"],
        balance_written=counts["balance_written"],
        daily_written=counts["daily_written"],
        bill_written=counts["bill_written"],
        duration_ms=duration_ms,
        error_code=error_code,
        error_message=error_message,
        login_expired=login_expired,
    )
    extra_logs = [done]
    for item in household_errors:
        extra_logs.append(
            fetch_log_record(
                run_id=run_id,
                status="failed",
                stage="fetch",
                ingested_at=unix_seconds(now_beijing()),
                household=item.get("household") or {},
                account=item.get("account") or {},
                error_code=classify_error(item.get("error") or "", item.get("login_expired")),
                error_message=item.get("error") or "",
                login_expired=1 if item.get("login_expired") else 0,
            )
        )
    try:
        write_logs(extra_logs)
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


def login_sms(phone: str, context: Any | None = None) -> dict[str, Any]:
    state_store = make_state_store(context)
    data_dir = Path(tempfile.mkdtemp(prefix="sgcc-login-"))
    os.chmod(data_dir, 0o700)
    state_store.download(data_dir)
    runtime = SgccRuntime(data_dir)
    try:
        runtime.start()
        result = runtime.send_sms(phone)
        # Keep process data; pending login is in memory, so persist after verify only.
        return {"status": "sms_sent", "code_key": result.get("code_key", ""), "data_dir": str(data_dir)}
    finally:
        runtime.stop()


def login_verify(phone: str, code: str, code_key: str = "", context: Any | None = None) -> dict[str, Any]:
    """SMS verify needs the same process that sent SMS because pending codeKey is in memory.

    The dashboard keeps one runtime alive between sms and verify. This helper is for
    a single-process CLI flow.
    """
    raise SgccRuntimeError("请在同一次登录会话中完成验证码校验")
