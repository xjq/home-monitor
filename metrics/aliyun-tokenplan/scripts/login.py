#!/usr/bin/env python3
"""校验阿里云百炼 Token Plan RAM 只读凭据并同步到 OSS。"""
from __future__ import annotations

import argparse
import csv
import getpass
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tokenplan_monitor.client import TokenPlanClient, TokenPlanError  # noqa: E402
from tokenplan_monitor.mapping import snapshot_from_payloads  # noqa: E402
from tokenplan_monitor.store_factory import make_state_store  # noqa: E402
from tokenplan_monitor.timeutil import now_beijing  # noqa: E402


def _read_csv_ak(csv_path: Path) -> tuple[str, str]:
    with csv_path.open("r", newline="", encoding="utf-8-sig") as fp:
        rows = list(csv.DictReader(fp))
    if not rows:
        raise SystemExit(f"CSV 文件为空: {csv_path}")
    row = rows[0]
    ak = next((v.strip() for k, v in row.items() if "key" in k.lower() and "id" in k.lower() and v), "")
    sk = next((v.strip() for k, v in row.items() if "secret" in k.lower() and v), "")
    if not ak or not sk:
        raise SystemExit("CSV 中未找到 AccessKeyId / AccessKeySecret 列")
    return ak, sk


def _fmt_wan(credits: float) -> str:
    return f"{credits / 10000.0:.1f}万"


def main() -> None:
    parser = argparse.ArgumentParser(description="校验并保存阿里云 Token Plan 采集凭据到 OSS")
    parser.add_argument("--csv", default="", help="RAM 用户 AccessKey CSV 文件路径（不会上传原文件）")
    parser.add_argument("--access-key-id", default="", help="目标账号的只读 RAM AccessKeyId")
    parser.add_argument("--access-key-secret", default="", help="目标账号的只读 RAM AccessKeySecret")
    parser.add_argument("--account-label", default="quanxi", help="面板展示的脱敏账号标签（默认 quanxi）")
    parser.add_argument("--region", default="cn-beijing", help="百炼地域（默认 cn-beijing）")
    args = parser.parse_args()

    if args.csv:
        ak, sk = _read_csv_ak(Path(args.csv))
    else:
        ak = args.access_key_id.strip() or input("请输入目标账号 RAM AccessKeyId: ").strip()
        sk = args.access_key_secret.strip() or getpass.getpass("请输入目标账号 RAM AccessKeySecret: ").strip()

    if not ak or not sk:
        raise SystemExit("缺少 AccessKeyId 或 AccessKeySecret")

    client = TokenPlanClient(ak, sk, region=args.region, account_label=args.account_label)
    collected_at = now_beijing()
    try:
        subscription = client.fetch_subscription()
        usage = client.fetch_usage()
        addon_summary = client.fetch_addon_summary()
        addon_list = client.fetch_addon_list()
    except TokenPlanError as exc:
        raise SystemExit(f"凭据校验失败: {exc}") from exc

    billing = None
    try:
        billing = client.fetch_billing_overview(collected_at.strftime("%Y-%m"))
    except Exception as exc:  # noqa: BLE001
        print(f"提示：账单接口暂不可用（不影响配额监控）: {exc}")

    snapshot = snapshot_from_payloads(
        account_label=args.account_label,
        subscription=subscription,
        usage=usage,
        addon_summary=addon_summary,
        addon_list=addon_list,
        billing=billing,
        collected_at=collected_at,
    )

    store = make_state_store()
    data_dir = Path(tempfile.mkdtemp(prefix="tokenplan-login-"))
    os.chmod(data_dir, 0o700)
    client.save(data_dir)
    store.upload(data_dir)

    print("凭据校验通过并已同步到状态存储")
    print(f"账号标签: {snapshot['account_label']} ({snapshot['plan_tier'] or 'personal'})")
    print(
        f"主套餐剩余: {_fmt_wan(snapshot['plan_remain_credits'])} / {_fmt_wan(snapshot['plan_total_credits'])}"
        f" (已用 {snapshot['plan_used_percent']}%)"
    )
    print(
        f"额外用量包剩余: {_fmt_wan(snapshot['addon_remain_credits'])}"
        f" (有效包 {snapshot['addon_nonempty_count']} 个)"
    )
    if snapshot["month_spend_yuan"] > 0:
        print(f"{snapshot['bill_month']} 月 Token Plan 支出: ¥{snapshot['month_spend_yuan']:.2f}")


if __name__ == "__main__":
    main()
