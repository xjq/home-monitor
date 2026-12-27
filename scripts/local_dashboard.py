#!/usr/bin/env python3
"""Serve the dashboard locally with in-memory sample SLS data."""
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

from home_monitor.mapping import fetch_log_record, records_from_state  # noqa: E402
from home_monitor.panel import build_panel  # noqa: E402
from home_monitor.sls import MemoryLogStore  # noqa: E402

BEIJING = timezone(timedelta(hours=8))
STATIC = ROOT / "src" / "dashboard" / "static"
STORE = MemoryLogStore()


def seed() -> None:
    state = {
        "updated_at": "2026-12-28 01:46:00",
        "ok": True,
        "accounts": [
            {
                "name": "home",
                "phone_mask": "138****5678",
                "logged_in": True,
                "ok": True,
                "login_expired": False,
                "households": [
                    {
                        "id": "h292065",
                        "cons_no_tail": "292065",
                        "balance": 90.78,
                        "payable": 0,
                        "is_prepay": True,
                        "balance_mode": "balance",
                        "avg_price": 0.4733,
                        "amt_time": "2026-12-28 01:40:00",
                        "days": [
                            {"date": "2026-12-14", "total": 15.58},
                            {"date": "2026-12-15", "total": 53.46},
                            {"date": "2026-12-18", "total": 39.96},
                            {"date": "2026-12-21", "total": 15.44},
                            {"date": "2026-12-22", "total": 51.90},
                            {"date": "2026-12-24", "total": 27.60},
                            {"date": "2026-12-25", "total": 46.21},
                        ],
                        "months": [{"ym": "2026-11", "fee": 106.97, "pq": 226}],
                    },
                    {
                        "id": "h181065",
                        "cons_no_tail": "181065",
                        "balance": 337.41,
                        "payable": 0,
                        "is_prepay": True,
                        "balance_mode": "balance",
                        "avg_price": 0.5383,
                        "amt_time": "2026-12-28 01:40:00",
                        "days": [
                            {"date": "2026-12-20", "total": 14.66},
                            {"date": "2026-12-21", "total": 8.45},
                            {"date": "2026-12-22", "total": 10.09},
                            {"date": "2026-12-23", "total": 10.05},
                            {"date": "2026-12-24", "total": 13.04},
                            {"date": "2026-12-25", "total": 13.27},
                            {"date": "2026-12-26", "total": 14.24},
                        ],
                        "months": [{"ym": "2026-11", "fee": 171.18, "pq": 318}],
                    },
                ],
            }
        ],
    }
    now = datetime(2026, 12, 28, 1, 46, tzinfo=BEIJING)
    records, counts, _ = records_from_state(state, collected_at=now)
    STORE.put(records)
    STORE.put(
        [
            fetch_log_record(
                run_id="localdemo",
                status="success",
                stage="done",
                ingested_at=int(now.timestamp()),
                household_count=counts["household_count"],
                balance_written=counts["balance_written"],
                daily_written=counts["daily_written"],
                bill_written=counts["bill_written"],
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
        types = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
        self._send(200, target.read_bytes(), types.get(target.suffix, "text/plain"))


def main() -> None:
    seed()
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"local dashboard http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
