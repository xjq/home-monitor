from __future__ import annotations

import os
from typing import Any

from web_panel.credentials import load_credentials
from web_panel.sls import (
    MemoryLogStore,
    SlsLogStore,
    power_logstore_name,
    project_name,
    region_name,
    sls_endpoint,
    tokenplan_logstore_name,
    unicom_logstore_name,
)


def running_in_fc() -> bool:
    return bool(os.environ.get("FC_FUNCTION_NAME") or os.environ.get("FC_INSTANCE_ID"))


def make_log_stores(context: Any | None = None) -> tuple[Any, Any, Any]:
    if os.environ.get("HOME_MONITOR_MEMORY") == "1":
        return MemoryLogStore(), MemoryLogStore(), MemoryLogStore()
    access_key_id, access_key_secret, token = load_credentials(context)
    region = region_name()
    endpoint = sls_endpoint(region, intranet=running_in_fc())
    project = project_name()
    power_store = SlsLogStore(
        endpoint,
        access_key_id,
        access_key_secret,
        token,
        project=project,
        logstore=power_logstore_name(),
    )
    unicom_store = SlsLogStore(
        endpoint,
        access_key_id,
        access_key_secret,
        token,
        project=project,
        logstore=unicom_logstore_name(),
    )
    tokenplan_store = SlsLogStore(
        endpoint,
        access_key_id,
        access_key_secret,
        token,
        project=project,
        logstore=tokenplan_logstore_name(),
    )
    return power_store, unicom_store, tokenplan_store
