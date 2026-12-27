#!/usr/bin/env python3
"""Serve the Unicom dashboard locally with in-memory sample SLS data."""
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

from unicom_monitor.mapping import fetch_log_record, records_from_snapshot  # noqa: E402
from unicom_monitor.panel import build_panel  # noqa: E402
from unicom_monitor.sls import MemoryLogStore  # noqa: E402

BEIJING = timezone(timedelta(hours=8))
STATIC = ROOT / "src" / "dashboard" / "static"
STORE = MemoryLogStore()


def seed() -> None:
    snapshot = {
        "phone": "18600008046",
        "card_role": "ViceCard",
        "package_name": "冰激凌5G-A套餐149元光速版（北京）",
        "balance_yuan": 284.80,
        "real_fee_yuan": 159.10,
        "carry_yuan": 443.90,
        "owed_yuan": 0,
        "billing_hold": 0,
        "general_remain_gb": 7.66,
        "general_used_mb": 101740.97,
        "exclusive_remain_gb": 100,
        "other_used_mb": 0.03,
        "voice_remain_min": 945,
        "voice_used_min": 55,
        "sms_remain": 0,
        "sms_exceed": 1,
        "flow_warn": 1,
        "source_updated_at": "2026-12-28 03:31:18",
        "packs": [
            {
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
        ],
    }
    now = datetime(2026, 12, 28, 3, 31, tzinfo=BEIJING)
    records, counts = records_from_snapshot(snapshot, now)
    STORE.put(records)
    STORE.put(
        [
            fetch_log_record(
                run_id="localdemo",
                status="success",
                stage="done",
                ingested_at=int(now.timestamp()),
                snapshot=snapshot,
                balance_written=counts["balance_written"],
                usage_written=counts["usage_written"],
                pack_written=counts["pack_written"],
            )
        ]
    )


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
            payload = json.dumps(build_panel(STORE), ensure_ascii=False).encode("utf-8")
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
        }
        self._send(200, target.read_bytes(), types.get(target.suffix, "text/plain"))


def main() -> None:
    seed()
    port = int(os.environ.get("PORT", "8081"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"local dashboard http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
