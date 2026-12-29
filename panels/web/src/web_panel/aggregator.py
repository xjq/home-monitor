from __future__ import annotations

import time
from typing import Any

from web_panel.power import build_power_section, sanitize_error
from web_panel.tokenplan import build_tokenplan_section
from web_panel.unicom import build_unicom_section


def build_panel(
    power_store: Any,
    unicom_store: Any,
    tokenplan_store: Any | None = None,
    now: int | None = None,
) -> dict[str, Any]:
    now = now or int(time.time())
    tp_store = tokenplan_store if tokenplan_store is not None else unicom_store

    try:
        power = build_power_section(power_store, now=now)
    except Exception as exc:  # noqa: BLE001
        power = {
            "fetch": {
                "status": "error",
                "error_code": "sls_query_error",
                "error_message": sanitize_error(str(exc)),
                "stale": False,
                "time": 0,
            },
            "households": [],
        }

    try:
        unicom = build_unicom_section(unicom_store, now=now)
    except Exception as exc:  # noqa: BLE001
        unicom = {
            "fetch": {
                "status": "error",
                "error_code": "sls_query_error",
                "error_message": sanitize_error(str(exc)),
                "stale": False,
                "time": 0,
            },
            "has_data": False,
            "packs": [],
            "forecast": {},
        }

    try:
        tokenplan = build_tokenplan_section(tp_store, now=now)
    except Exception as exc:  # noqa: BLE001
        tokenplan = {
            "fetch": {
                "status": "error",
                "error_code": "sls_query_error",
                "error_message": sanitize_error(str(exc)),
                "stale": False,
                "time": 0,
            },
            "has_data": False,
            "cycle": {},
        }

    return {
        "generated_at": now,
        "power": power,
        "unicom": unicom,
        "tokenplan": tokenplan,
    }
