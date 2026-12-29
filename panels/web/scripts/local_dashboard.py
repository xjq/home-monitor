#!/usr/bin/env python3
"""Serve the unified read-only web dashboard locally with in-memory sample SLS data."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["HOME_MONITOR_MEMORY"] = "1"

from web_panel.aggregator import build_panel  # noqa: E402
from web_panel.sls import MemoryLogStore  # noqa: E402

BEIJING = timezone(timedelta(hours=8))
STATIC = ROOT / "src" / "dashboard" / "static"
POWER_STORE = MemoryLogStore()
UNICOM_STORE = MemoryLogStore()
TOKENPLAN_STORE = MemoryLogStore()
DEMO_NOW = int(datetime(2026, 12, 29, 18, 20, tzinfo=BEIJING).timestamp())


def _day_unix(day_str: str) -> int:
    dt = datetime.strptime(day_str, "%Y-%m-%d").replace(tzinfo=BEIJING)
    return int(dt.timestamp())


def _month_unix(ym_str: str) -> int:
    dt = datetime.strptime(f"{ym_str}-01", "%Y-%m-%d").replace(tzinfo=BEIJING)
    return int(dt.timestamp())


def seed() -> None:
    power_ts = int(datetime(2026, 12, 28, 8, 1, tzinfo=BEIJING).timestamp())
    households = [
        {
            "household_id": "h292065",
            "cons_no_tail": "292065",
            "household_name": "户号尾号 292065",
            "account_mask": "138****5678",
            "balance_yuan": 90.78,
            "avg_price": 0.4733,
            "amt_time": "2026-12-28 08:00:00",
            "days": [
                ("2026-11-27", 28.40),
                ("2026-11-28", 41.20),
                ("2026-12-01", 19.60),
                ("2026-12-03", 36.80),
                ("2026-12-04", 22.10),
                ("2026-12-06", 44.50),
                ("2026-12-09", 31.20),
                ("2026-12-11", 48.30),
                ("2026-12-12", 18.90),
                ("2026-12-14", 15.58),
                ("2026-12-15", 53.46),
                ("2026-12-18", 39.96),
                ("2026-12-21", 15.44),
                ("2026-12-22", 51.90),
                ("2026-12-24", 27.60),
                ("2026-12-25", 46.21),
            ],
            "month": ("2026-11", 226.0, 106.97, 0.4733),
        },
        {
            "household_id": "h181065",
            "cons_no_tail": "181065",
            "household_name": "户号尾号 181065",
            "account_mask": "138****5678",
            "balance_yuan": 337.41,
            "avg_price": 0.5383,
            "amt_time": "2026-12-28 08:00:00",
            "days": [
                ("2026-11-27", 11.20),
                ("2026-11-28", 10.45),
                ("2026-11-29", 12.80),
                ("2026-11-30", 11.90),
                ("2026-12-01", 9.60),
                ("2026-12-02", 10.30),
                ("2026-12-03", 11.40),
                ("2026-12-04", 12.15),
                ("2026-12-05", 14.30),
                ("2026-12-06", 15.10),
                ("2026-12-07", 11.85),
                ("2026-12-08", 9.95),
                ("2026-12-09", 10.50),
                ("2026-12-10", 11.10),
                ("2026-12-11", 10.80),
                ("2026-12-12", 13.40),
                ("2026-12-13", 14.90),
                ("2026-12-14", 12.20),
                ("2026-12-15", 10.75),
                ("2026-12-16", 9.80),
                ("2026-12-17", 11.30),
                ("2026-12-18", 12.60),
                ("2026-12-19", 13.90),
                ("2026-12-20", 14.66),
                ("2026-12-21", 8.45),
                ("2026-12-22", 10.09),
                ("2026-12-23", 10.05),
                ("2026-12-24", 13.04),
                ("2026-12-25", 13.27),
                ("2026-12-26", 14.24),
            ],
            "month": ("2026-11", 318.0, 171.18, 0.5383),
        },
    ]
    power_records = []
    for h in households:
        common = {
            "metric": "home-power",
            "household_id": h["household_id"],
            "cons_no_tail": h["cons_no_tail"],
            "household_name": h["household_name"],
            "account_mask": h["account_mask"],
            "source": "sgcc-power",
            "ingested_at": power_ts,
        }
        power_records.append(
            {
                **common,
                "event_type": "balance",
                "__time__": power_ts,
                "balance_yuan": h["balance_yuan"],
                "avg_price": h["avg_price"],
                "amt_time": h["amt_time"],
            }
        )
        for d, kwh in h["days"]:
            power_records.append(
                {
                    **common,
                    "event_type": "daily_usage",
                    "__time__": _day_unix(d),
                    "usage_date": d,
                    "usage_kwh": kwh,
                    "data_status": "ready",
                }
            )
        ym, pq, fee, price = h["month"]
        power_records.append(
            {
                **common,
                "event_type": "monthly_bill",
                "__time__": _month_unix(ym),
                "bill_month": ym,
                "usage_kwh": pq,
                "fee_yuan": fee,
                "avg_price": price,
            }
        )
    power_records.append(
        {
            "metric": "home-power",
            "event_type": "fetch_log",
            "stage": "done",
            "status": "success",
            "__time__": power_ts,
            "ingested_at": power_ts,
            "household_count": 2,
            "balance_written": 2,
            "daily_written": 14,
            "duration_ms": 4820,
            "login_expired": 0,
        }
    )
    POWER_STORE.put(power_records)

    unicom_ts = int(datetime(2026, 12, 28, 8, 2, tzinfo=BEIJING).timestamp())
    unicom_common = {
        "metric": "unicom-bill",
        "phone_id": "u8046",
        "phone_tail": "8046",
        "phone_mask": "186****8046",
        "card_role": "vice",
        "package_name": "冰激凌5G-A套餐149元光速版（北京）",
        "source": "unicom-app",
        "ingested_at": unicom_ts,
    }
    # Daily usage snapshots across December (57.01 GB general quota).
    total_general_gb = 57.01
    unicom_daily_remain = [
        (2, 55.8), (3, 53.9), (4, 52.7), (5, 50.1), (6, 48.8), (7, 45.2),
        (8, 43.9), (9, 41.6), (10, 40.2), (11, 37.8), (12, 35.1), (13, 33.4),
        (14, 30.2), (15, 29.0), (16, 27.6), (17, 25.1), (18, 22.9), (19, 21.8),
        (20, 19.4), (21, 18.2), (22, 16.5), (23, 15.1), (24, 13.8), (25, 11.4),
        (26, 10.2), (27, 8.9), (28, 7.66),
    ]
    unicom_snapshots = []
    for day_num, remain_gb in unicom_daily_remain:
        snap_ts = int(datetime(2026, 12, day_num, 8, 2, tzinfo=BEIJING).timestamp())
        used_mb = round(max(0.0, (total_general_gb - remain_gb) * 1024.0), 2)
        unicom_snapshots.append(
            {
                **unicom_common,
                "event_type": "usage_snapshot",
                "__time__": snap_ts,
                "ingested_at": snap_ts,
                "general_remain_gb": remain_gb,
                "general_used_mb": used_mb,
                "exclusive_remain_gb": 100.0,
                "other_used_mb": 0.03,
                "voice_remain_min": 945,
                "voice_used_min": 55,
                "sms_remain": 0,
                "sms_exceed": 1,
                "flow_warn": 1 if remain_gb < 10 else 0,
                "source_updated_at": f"2026-12-{day_num:02d} 08:02:18",
            }
        )

    UNICOM_STORE.put(
        [
            {
                **unicom_common,
                "event_type": "balance",
                "__time__": unicom_ts,
                "balance_yuan": 284.80,
                "real_fee_yuan": 159.10,
                "carry_yuan": 443.90,
                "owed_yuan": 0,
                "billing_hold": 0,
            },
            *unicom_snapshots,
            {
                **unicom_common,
                "event_type": "resource_pack",
                "__time__": unicom_ts,
                "pack_name": "冰激凌套餐国内流量",
                "pack_item": "套内国内流量(50.00G)",
                "flow_type": "general",
                "total_mb": 58380.22,
                "used_mb": 50540.96,
                "remain_mb": 7839.26,
                "used_percent": 87,
                "end_date": "",
                "unlimited": 0,
            },
            {
                **unicom_common,
                "event_type": "resource_pack",
                "__time__": unicom_ts,
                "pack_name": "联通云盘专属定向流量-100GB",
                "pack_item": "套餐内专享免费流量(100.00G)",
                "flow_type": "exclusive",
                "total_mb": 102400,
                "used_mb": 0,
                "remain_mb": 102400,
                "used_percent": 0,
                "end_date": "长期有效",
                "unlimited": 0,
            },
            {
                **unicom_common,
                "event_type": "fetch_log",
                "stage": "done",
                "status": "success",
                "__time__": unicom_ts,
                "login_expired": 0,
                "billing_hold": 0,
            },
        ]
    )

    tp_cycle_start = int(datetime(2026, 12, 25, 0, 0, tzinfo=BEIJING).timestamp())
    tp_cycle_end = int(datetime(2027, 1, 25, 0, 0, tzinfo=BEIJING).timestamp())
    tp_common = {
        "metric": "aliyun-tokenplan",
        "source": "aliyun-modelstudio",
        "account_label": "quanxi",
        "plan_tier": "pro",
        "instance_tail": "lo8u0g",
    }
    tp_points = [
        (datetime(2026, 12, 25, 18, 0, tzinfo=BEIJING), 188500.0),
        (datetime(2026, 12, 26, 18, 0, tzinfo=BEIJING), 171200.0),
        (datetime(2026, 12, 27, 18, 0, tzinfo=BEIJING), 155400.0),
        (datetime(2026, 12, 28, 18, 0, tzinfo=BEIJING), 141900.0),
        (datetime(2026, 12, 29, 18, 17, tzinfo=BEIJING), 127616.79),
    ]
    tp_records = []
    for snap_dt, plan_rem in tp_points:
        snap_ts = int(snap_dt.timestamp())
        plan_used = round(200000.0 - plan_rem, 2)
        tp_records.append(
            {
                **tp_common,
                "event_type": "usage_snapshot",
                "__time__": snap_ts,
                "ingested_at": snap_ts,
                "sub_status": "VALID",
                "auto_renew": 1,
                "cycle_start": tp_cycle_start,
                "cycle_end": tp_cycle_end,
                "plan_total_credits": 200000.0,
                "plan_used_credits": plan_used,
                "plan_remain_credits": plan_rem,
                "plan_used_percent": round(plan_used / 200000.0 * 100.0, 2),
                "promo_total_credits": 0.0,
                "promo_used_credits": 0.0,
                "addon_active_count": 5,
                "addon_nonempty_count": 2,
                "addon_total_credits": 100000.0,
                "addon_remain_credits": 36249.61,
                "addon_cycle_credits": 36249.61,
                "addon_nearest_expire": int(datetime(2027, 1, 14, 0, 0, tzinfo=BEIJING).timestamp()),
                "bill_month": "2026-12",
                "month_spend_yuan": 906.27,
            }
        )
    latest_tp_ts = int(tp_points[-1][0].timestamp())
    tp_records.append(
        {
            **tp_common,
            "event_type": "fetch_log",
            "stage": "done",
            "status": "success",
            "__time__": latest_tp_ts,
            "ingested_at": latest_tp_ts,
            "usage_written": 1,
            "addon_written": 5,
            "duration_ms": 860,
            "login_expired": 0,
        }
    )
    TOKENPLAN_STORE.put(tp_records)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/panel":
            payload = json.dumps(
                build_panel(POWER_STORE, UNICOM_STORE, TOKENPLAN_STORE, now=DEMO_NOW), ensure_ascii=False
            ).encode("utf-8")
            self._send(200, payload, "application/json; charset=utf-8")
            return
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        target = (STATIC / rel).resolve()
        if not str(target).startswith(str(STATIC.resolve())) or not target.exists():
            self._send(404, b"not found", "text/plain")
            return
        types = {
            ".html": "text/html; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".svg": "image/svg+xml",
        }
        self._send(200, target.read_bytes(), types.get(target.suffix, "text/plain"))


def main() -> None:
    seed()
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"local dashboard http://127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
