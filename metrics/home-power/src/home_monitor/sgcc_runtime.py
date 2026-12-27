from __future__ import annotations

import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class SgccRuntimeError(RuntimeError):
    pass


def binary_path() -> str:
    env = os.environ.get("SGCC_POWER_BIN")
    if env:
        return env
    candidates = [
        Path(__file__).resolve().parents[2] / "bin" / "sgcc-power",
        Path("/code/bin/sgcc-power"),
        Path("/opt/sgcc-power"),
        Path("bin/sgcc-power"),
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    return "sgcc-power"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class SgccRuntime:
    def __init__(self, data_dir: str | Path, binary: str | None = None) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.data_dir, 0o700)
        self.binary = binary or binary_path()
        self.port = _free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        self.proc: subprocess.Popen[str] | None = None

    def start(self, timeout: float = 45.0) -> None:
        env = os.environ.copy()
        env["SGCC_DATA_DIR"] = str(self.data_dir)
        env["SGCC_ADDR"] = f"127.0.0.1:{self.port}"
        env["TZ"] = "Asia/Shanghai"
        self.proc = subprocess.Popen(
            [self.binary],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        deadline = time.time() + timeout
        last_error = "sgcc-power 启动超时"
        while time.time() < deadline:
            if self.proc.poll() is not None:
                output = self.proc.stdout.read() if self.proc.stdout else ""
                raise SgccRuntimeError(f"sgcc-power 启动失败: {output[-400:]}")
            try:
                self.get("/api/state")
                return
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                time.sleep(0.3)
        raise SgccRuntimeError(last_error)

    def stop(self) -> None:
        if not self.proc:
            return
        self.proc.terminate()
        try:
            self.proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
        self.proc = None

    def __enter__(self) -> "SgccRuntime":
        self.start()
        return self

    def __exit__(self, *args: object) -> None:
        self.stop()

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 30.0) -> Any:
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise SgccRuntimeError(f"{path} HTTP {exc.code}: {body[:200]}") from exc

    def get(self, path: str) -> Any:
        return self.request("GET", path)

    def post(self, path: str, payload: dict[str, Any] | None = None) -> Any:
        return self.request("POST", path, payload or {})

    def state(self) -> dict[str, Any]:
        data = self.get("/api/state")
        if not isinstance(data, dict):
            raise SgccRuntimeError("国网快照格式无法解析")
        return data

    def history_daily(self, household_id: str, days: int = 30) -> list[dict[str, Any]]:
        try:
            data = self.get(f"/api/history/daily?id={household_id}&days={days}")
        except SgccRuntimeError:
            return []
        rows = data.get("days") if isinstance(data, dict) else None
        return rows if isinstance(rows, list) else []

    def history_monthly(self, household_id: str) -> list[dict[str, Any]]:
        try:
            data = self.get(f"/api/history/monthly?id={household_id}")
        except SgccRuntimeError:
            return []
        rows = data.get("months") if isinstance(data, dict) else None
        return rows if isinstance(rows, list) else []

    def send_sms(self, phone: str) -> dict[str, Any]:
        return self.post("/api/login/sms", {"phone": phone})

    def verify_sms(self, phone: str, code: str, code_key: str = "") -> dict[str, Any]:
        payload = {"phone": phone, "code": code}
        if code_key:
            payload["code_key"] = code_key
        result = self.post("/api/login/verify", payload)
        # Verify starts a background refresh; wait until snapshot updates.
        self.wait_until_logged_in(timeout=60)
        return result

    def wait_until_logged_in(self, timeout: float = 60.0) -> dict[str, Any]:
        deadline = time.time() + timeout
        last: dict[str, Any] = {}
        while time.time() < deadline:
            last = self.state()
            accounts = last.get("accounts") or []
            if any(acc.get("logged_in") for acc in accounts):
                if last.get("updated_at"):
                    return last
            time.sleep(0.5)
        return last
