from __future__ import annotations

import copy
import os
from typing import Any, Iterable

INDEX_KEYS = {
    "metric": "text",
    "event_type": "text",
    "source": "text",
    "ingested_at": "long",
    "account_label": "text",
    "plan_tier": "text",
    "instance_tail": "text",
    "sub_status": "text",
    "auto_renew": "long",
    "cycle_start": "long",
    "cycle_end": "long",
    "plan_total_credits": "double",
    "plan_used_credits": "double",
    "plan_remain_credits": "double",
    "plan_used_percent": "double",
    "promo_total_credits": "double",
    "promo_used_credits": "double",
    "addon_active_count": "long",
    "addon_nonempty_count": "long",
    "addon_total_credits": "double",
    "addon_remain_credits": "double",
    "addon_cycle_credits": "double",
    "addon_nearest_expire": "long",
    "bill_month": "text",
    "month_spend_yuan": "double",
    "addon_id_tail": "text",
    "addon_tier": "text",
    "total_credits": "double",
    "remain_credits": "double",
    "start_at": "long",
    "end_at": "long",
    "remaining_days": "long",
    "pack_status": "text",
    "run_id": "text",
    "status": "text",
    "stage": "text",
    "usage_written": "long",
    "addon_written": "long",
    "duration_ms": "long",
    "error_code": "text",
    "error_message": "text",
    "login_expired": "long",
}


def sls_endpoint(region: str, intranet: bool = False) -> str:
    suffix = "-intranet.log.aliyuncs.com" if intranet else ".log.aliyuncs.com"
    return f"{region}{suffix}"


def project_name() -> str:
    return os.environ.get("SLS_PROJECT", "home-monitor-xjq")


def logstore_name() -> str:
    return os.environ.get("SLS_LOGSTORE", "home-monitor-metrics")


def region_name() -> str:
    return os.environ.get("ALIYUN_REGION") or os.environ.get("FC_REGION") or "cn-hangzhou"


class MemoryLogStore:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def put(self, records: Iterable[dict[str, Any]]) -> int:
        batch = [dict(item) for item in records]
        self.records.extend(batch)
        return len(batch)

    def query(self, query: str, from_time: int, to_time: int, limit: int = 100) -> list[dict[str, Any]]:
        matched = []
        for item in self.records:
            ts = int(item.get("__time__") or 0)
            if ts < from_time or ts > to_time:
                continue
            if _match_query(item, query):
                matched.append(item)
        matched.sort(key=lambda row: int(row.get("__time__") or 0), reverse=True)
        return matched[:limit]


def _match_query(item: dict[str, Any], query: str) -> bool:
    text = (query or "").strip()
    if not text or text == "*":
        return True
    clauses = [part.strip() for part in text.split(" and ")]
    for clause in clauses:
        if ":" not in clause:
            continue
        key, value = clause.split(":", 1)
        if str(item.get(key.strip(), "")) != value.strip():
            return False
    return True


class SlsLogStore:
    def __init__(
        self,
        endpoint: str,
        access_key_id: str,
        access_key_secret: str,
        security_token: str = "",
        project: str | None = None,
        logstore: str | None = None,
    ) -> None:
        from aliyun.log import LogClient

        self.project = project or project_name()
        self.logstore = logstore or logstore_name()
        self.client = LogClient(endpoint, access_key_id, access_key_secret, security_token or None)

    def put(self, records: Iterable[dict[str, Any]]) -> int:
        from aliyun.log import LogItem, PutLogsRequest

        items = []
        for record in records:
            item = LogItem()
            ts = int(record.get("__time__") or 0)
            item.set_time(ts)
            contents = []
            for key, value in record.items():
                if key == "__time__":
                    continue
                contents.append((str(key), "" if value is None else str(value)))
            item.set_contents(contents)
            items.append(item)
        written = 0
        for offset in range(0, len(items), 100):
            chunk = items[offset : offset + 100]
            request = PutLogsRequest(self.project, self.logstore, "", "", chunk, compress=False)
            self.client.put_logs(request)
            written += len(chunk)
        return written

    def query(self, query: str, from_time: int, to_time: int, limit: int = 100) -> list[dict[str, Any]]:
        response = self.client.get_log(
            self.project,
            self.logstore,
            from_time,
            to_time,
            query=query,
            size=limit,
            reverse=True,
        )
        rows = []
        for log in response.get_logs():
            item = dict(log.get_contents())
            item["__time__"] = log.get_time()
            rows.append(item)
        return rows


def build_index_config() -> Any:
    from aliyun.log import IndexConfig, IndexKeyConfig, IndexLineConfig

    line = IndexLineConfig([" ", ",", ":", "\t"], False)
    keys = {}
    for name, kind in INDEX_KEYS.items():
        keys[name] = IndexKeyConfig([",", ":", " "], False, kind, doc_value=True)
    return IndexConfig(ttl=365, line_config=line, key_config_list=keys)


def merge_index_json(existing: dict[str, Any] | None, desired: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Merge desired index keys into existing index JSON without dropping other metrics' keys."""
    if not existing:
        return copy.deepcopy(desired), True
    merged = copy.deepcopy(existing)
    changed = False
    if "line" not in merged and "line" in desired:
        merged["line"] = copy.deepcopy(desired["line"])
        changed = True
    keys = merged.get("keys")
    if not isinstance(keys, dict):
        keys = {}
        merged["keys"] = keys
    for name, spec in (desired.get("keys") or {}).items():
        if name not in keys:
            keys[name] = copy.deepcopy(spec)
            changed = True
    return merged, changed
