from __future__ import annotations

import os
from typing import Any

from tokenplan_monitor.credentials import load_credentials
from tokenplan_monitor.oss_state import LocalStateStore, OssStateStore, oss_endpoint
from tokenplan_monitor.sls import MemoryLogStore, SlsLogStore, region_name, sls_endpoint


def running_in_fc() -> bool:
    return bool(os.environ.get("FC_FUNCTION_NAME") or os.environ.get("FC_INSTANCE_ID"))


def make_log_store(context: Any | None = None):
    if os.environ.get("HOME_MONITOR_MEMORY") == "1":
        return MemoryLogStore()
    access_key_id, access_key_secret, token = load_credentials(context)
    region = region_name()
    return SlsLogStore(
        sls_endpoint(region, intranet=running_in_fc()),
        access_key_id,
        access_key_secret,
        token,
    )


def make_state_store(context: Any | None = None):
    local_root = os.environ.get("LOCAL_STATE_DIR")
    if local_root:
        return LocalStateStore(local_root)
    if os.environ.get("HOME_MONITOR_MEMORY") == "1":
        return LocalStateStore(os.environ.get("TMPDIR", "/tmp") + "/tokenplan-monitor-state")
    access_key_id, access_key_secret, token = load_credentials(context)
    region = region_name()
    return OssStateStore(
        oss_endpoint(region, intranet=running_in_fc()),
        access_key_id,
        access_key_secret,
        token,
    )
