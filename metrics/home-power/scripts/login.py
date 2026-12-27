#!/usr/bin/env python3
"""本地短信登录网上国网，并把登录态保存到 LOCAL_STATE_DIR 或 OSS。"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from home_monitor.sgcc_runtime import SgccRuntime  # noqa: E402
from home_monitor.store_factory import make_state_store  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="短信登录网上国网并保存登录态")
    parser.add_argument("--phone", required=True, help="网上国网手机号")
    parser.add_argument("--code", default="", help="短信验证码；省略则发送验证码后等待输入")
    args = parser.parse_args()

    store = make_state_store()
    data_dir = Path(tempfile.mkdtemp(prefix="sgcc-login-"))
    os.chmod(data_dir, 0o700)
    store.download(data_dir)
    runtime = SgccRuntime(data_dir)
    runtime.start()
    try:
        sent = runtime.send_sms(args.phone)
        print("验证码已发送")
        code = args.code.strip() or input("请输入 6 位验证码: ").strip()
        runtime.verify_sms(args.phone, code, sent.get("code_key", ""))
        store.upload(data_dir)
        state = runtime.state()
        print("登录成功")
        for account in state.get("accounts") or []:
            for household in account.get("households") or []:
                print(
                    f"户号尾号 {household.get('cons_no_tail')} 余额 {household.get('balance')}"
                )
    finally:
        runtime.stop()


if __name__ == "__main__":
    main()
