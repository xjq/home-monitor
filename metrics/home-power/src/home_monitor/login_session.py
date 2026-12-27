from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path
from typing import Any

from home_monitor.sgcc_runtime import SgccRuntime
from home_monitor.store_factory import make_state_store

_SESSION: dict[str, Any] = {"runtime": None, "data_dir": None, "phone": "", "started": 0.0}
SESSION_TTL = 10 * 60


def _cleanup() -> None:
    runtime = _SESSION.get("runtime")
    if runtime is not None:
        try:
            runtime.stop()
        except Exception:
            pass
    _SESSION.update({"runtime": None, "data_dir": None, "phone": "", "started": 0.0})


def _ensure_runtime(context: Any | None = None) -> SgccRuntime:
    now = time.time()
    runtime = _SESSION.get("runtime")
    if runtime is not None and now - float(_SESSION.get("started") or 0) < SESSION_TTL:
        return runtime
    _cleanup()
    state_store = make_state_store(context)
    data_dir = Path(tempfile.mkdtemp(prefix="sgcc-login-"))
    os.chmod(data_dir, 0o700)
    state_store.download(data_dir)
    runtime = SgccRuntime(data_dir)
    runtime.start()
    _SESSION.update({"runtime": runtime, "data_dir": str(data_dir), "started": now})
    return runtime


def send_login_sms(phone: str, context: Any | None = None) -> dict[str, Any]:
    runtime = _ensure_runtime(context)
    result = runtime.send_sms(phone)
    _SESSION["phone"] = phone
    _SESSION["started"] = time.time()
    return {"status": "sms_sent", "code_key": result.get("code_key", "")}


def verify_login_sms(phone: str, code: str, code_key: str = "", context: Any | None = None) -> dict[str, Any]:
    runtime = _SESSION.get("runtime")
    if runtime is None:
        raise RuntimeError("请先请求短信验证码")
    runtime.verify_sms(phone, code, code_key)
    state_store = make_state_store(context)
    state_store.upload(_SESSION["data_dir"])
    state = runtime.state()
    _cleanup()
    households = []
    for account in state.get("accounts") or []:
        for household in account.get("households") or []:
            households.append(
                {
                    "cons_no_tail": household.get("cons_no_tail"),
                    "balance": household.get("balance"),
                }
            )
    return {"status": "login_ok", "households": households}
