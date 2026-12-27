#!/usr/bin/env python3
"""本地登录联通。如果需要安全验证，请改用面板完成滑块或点选。"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from unicom_monitor.client import UnicomClient, UnicomError  # noqa: E402
from unicom_monitor.store_factory import make_state_store  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="短信登录中国联通并保存登录态")
    parser.add_argument("--phone", required=True, help="联通手机号")
    parser.add_argument("--code", default="", help="短信验证码；省略则发送验证码后等待输入")
    parser.add_argument("--result-token", default="", help="官方安全验证通过后的 resultToken，可选")
    args = parser.parse_args()

    store = make_state_store()
    data_dir = Path(tempfile.mkdtemp(prefix="unicom-login-"))
    os.chmod(data_dir, 0o700)
    store.download(data_dir)
    client = UnicomClient(args.phone)
    started = client.send_sms(args.result_token)
    if started.get("status") == "captcha_required":
        client.save(data_dir, pending=True)
        store.upload(data_dir)
        raise SystemExit(
            "登录需要安全验证。请打开监控面板，输入手机号后完成滑块或点选，再填写短信验证码。"
        )
    print(started.get("message") or "验证码已发送")
    code = args.code.strip() or input("请输入 6 位验证码: ").strip()
    try:
        client.login_with_sms(code)
    except UnicomError as exc:
        raise SystemExit(str(exc)) from exc
    client.save(data_dir)
    store.upload(data_dir)
    print("登录成功")
    balance = client.fetch_balance()
    usage = client.fetch_usage()
    print(f"剩余话费 {balance.get('curntbalancecust')} 元")
    print(f"剩余通用流量 {usage.get('canUseFlowAll')} {usage.get('canuseFlowAllUnit') or 'GB'}")


if __name__ == "__main__":
    main()
