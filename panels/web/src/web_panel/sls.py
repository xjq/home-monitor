from __future__ import annotations

import os
from typing import Any, Iterable


def sls_endpoint(region: str, intranet: bool = False) -> str:
    suffix = "-intranet.log.aliyuncs.com" if intranet else ".log.aliyuncs.com"
    return f"{region}{suffix}"


def project_name() -> str:
    return os.environ.get("SLS_PROJECT", "home-monitor-xjq")


def shared_logstore_name() -> str:
    return os.environ.get("SLS_LOGSTORE") or "home-monitor-metrics"


def power_logstore_name() -> str:
    return os.environ.get("POWER_SLS_LOGSTORE") or os.environ.get("SLS_LOGSTORE_POWER") or shared_logstore_name()


def unicom_logstore_name() -> str:
    return os.environ.get("UNICOM_SLS_LOGSTORE") or os.environ.get("SLS_LOGSTORE_UNICOM") or shared_logstore_name()


def tokenplan_logstore_name() -> str:
    return os.environ.get("TOKENPLAN_SLS_LOGSTORE") or os.environ.get("SLS_LOGSTORE_TOKENPLAN") or shared_logstore_name()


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
        logstore: str = "",
    ) -> None:
        from aliyun.log import LogClient

        self.project = project or project_name()
        self.logstore = logstore
        self.client = LogClient(endpoint, access_key_id, access_key_secret, security_token or None)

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
