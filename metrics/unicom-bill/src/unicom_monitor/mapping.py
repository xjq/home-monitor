from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta
from typing import Any

from unicom_monitor.timeutil import now_beijing, unix_seconds

METRIC = "unicom-bill"
SOURCE = "unicom-app"
PHONE_RE = re.compile(r"1\d{10}")
TOKEN_RE = re.compile(r"(token|验证码|cookie|ecs_token|token_online)[=: ]+\S+", re.I)


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def phone_id_of(phone: str) -> str:
    return hashlib.sha256(str(phone or "").encode("utf-8")).hexdigest()[:16]


def mask_phone(phone: str) -> str:
    text = str(phone or "")
    if len(text) == 11 and text.isdigit():
        return f"{text[:3]}****{text[-4:]}"
    return PHONE_RE.sub(lambda m: m.group(0)[:3] + "****" + m.group(0)[-4:], text)


def sanitize_error(message: str) -> str:
    text = str(message or "").strip()
    text = PHONE_RE.sub(lambda m: m.group(0)[:3] + "****" + m.group(0)[-4:], text)
    text = TOKEN_RE.sub("[redacted]", text)
    return text[:180]


def classify_error(message: str, login_expired: bool = False) -> str:
    text = message or ""
    lower = text.lower()
    if login_expired or ("登录" in text and ("过期" in text or "失效" in text or "重新登录" in text)):
        return "login_expired"
    if "安全验证" in text or "图形验证码" in text or "captcha" in lower:
        return "captcha_required"
    if "出账" in text or "billing" in lower:
        return "billing_hold"
    if "timeout" in lower or "超时" in text:
        return "upstream_timeout"
    if "json" in lower or "解析" in text:
        return "parse_error"
    if "sls" in lower or "写入" in text:
        return "sls_write_error"
    if text:
        return "upstream_error"
    return "unknown"


def common_fields(snapshot: dict[str, Any], ingested_at: int) -> dict[str, Any]:
    phone = str(snapshot.get("phone") or "")
    return {
        "metric": METRIC,
        "phone_id": phone_id_of(phone),
        "phone_tail": phone[-4:] if len(phone) >= 4 else "",
        "phone_mask": mask_phone(phone),
        "card_role": "vice" if str(snapshot.get("card_role") or "") == "ViceCard" else "primary",
        "package_name": str(snapshot.get("package_name") or ""),
        "source": SOURCE,
        "ingested_at": ingested_at,
    }


def flow_type_of(value: Any) -> str:
    text = str(value or "")
    if text in {"1", "general"}:
        return "general"
    if text in {"2", "exclusive"}:
        return "exclusive"
    return "other"


def packs_from_usage(usage: dict[str, Any]) -> list[dict[str, Any]]:
    packs = []
    for group in usage.get("resources") or []:
        if not isinstance(group, dict) or group.get("type") != "flow":
            continue
        for item in group.get("details") or []:
            if not isinstance(item, dict):
                continue
            packs.append(
                {
                    "pack_name": str(item.get("feePolicyName") or item.get("addUpItemName") or ""),
                    "pack_item": str(item.get("addUpItemName") or ""),
                    "flow_type": flow_type_of(item.get("flowType")),
                    "total_mb": as_float(item.get("total")),
                    "used_mb": as_float(item.get("use")),
                    "remain_mb": as_float(item.get("remain")),
                    "used_percent": as_float(item.get("usedPercent")),
                    "end_date": str(item.get("endDate") or ""),
                    "unlimited": 1 if str(item.get("limited") or "") == "1" else 0,
                }
            )
    for group in usage.get("MlResources") or []:
        if not isinstance(group, dict):
            continue
        for item in group.get("details") or []:
            if not isinstance(item, dict):
                continue
            packs.append(
                {
                    "pack_name": str(item.get("feePolicyName") or ""),
                    "pack_item": str(item.get("feePolicyName") or "免流"),
                    "flow_type": "other",
                    "total_mb": 0.0,
                    "used_mb": as_float(item.get("use")),
                    "remain_mb": 0.0,
                    "used_percent": as_float(item.get("usedPercent")),
                    "end_date": str(item.get("endDate") or ""),
                    "unlimited": 1,
                }
            )
    return packs


def snapshot_from_payloads(
    *,
    phone: str,
    balance: dict[str, Any],
    usage: dict[str, Any],
    plan: dict[str, Any] | None = None,
    overview: dict[str, Any] | None = None,
) -> dict[str, Any]:
    plan = plan or {}
    overview = overview or {}
    packs = packs_from_usage(usage)
    general_used = sum(p["used_mb"] for p in packs if p["flow_type"] == "general")
    exclusive_remain = sum(p["remain_mb"] for p in packs if p["flow_type"] == "exclusive")
    other_used = sum(p["used_mb"] for p in packs if p["flow_type"] == "other")
    voice = next((g for g in usage.get("resources") or [] if isinstance(g, dict) and g.get("type") == "Voice"), {})
    sms = next((g for g in usage.get("resources") or [] if isinstance(g, dict) and g.get("type") == "smsList"), {})
    flow_resource = overview.get("flowResource") if isinstance(overview.get("flowResource"), dict) else {}
    billing_hold = 0 if "curntbalancecust" in balance else 1
    return {
        "phone": phone,
        "card_role": str(usage.get("businessType") or ""),
        "package_name": str(usage.get("packageName") or plan.get("productName") or ""),
        "balance_yuan": as_float(balance.get("curntbalancecust")),
        "real_fee_yuan": as_float(balance.get("realfeecustnew") or balance.get("totalrealfee")),
        "carry_yuan": as_float(balance.get("carryForwardFromLastMonth") or balance.get("newCarryForwardFromLastMonth")),
        "owed_yuan": as_float(balance.get("allbowefeecust")),
        "billing_hold": billing_hold,
        "general_remain_gb": as_float(usage.get("canUseFlowAll")),
        "general_used_mb": general_used or as_float(usage.get("allUserFlow")),
        "exclusive_remain_gb": round(exclusive_remain / 1024, 2),
        "other_used_mb": other_used,
        "voice_remain_min": as_float(voice.get("remainResource") or usage.get("canUseValueAll")),
        "voice_used_min": as_float(voice.get("userResource") or usage.get("voiceHeadUsed")),
        "sms_remain": as_float(usage.get("canUseSmsAll") or sms.get("remainResource")),
        "sms_exceed": as_float(usage.get("smsExceed")),
        "flow_warn": 1 if str(flow_resource.get("isWarn") or "") == "1" else 0,
        "source_updated_at": str(usage.get("time") or ""),
        "packs": packs,
    }


def records_from_snapshot(snapshot: dict[str, Any], collected_at: datetime | None = None) -> tuple[list[dict[str, Any]], dict[str, int]]:
    collected_at = collected_at or now_beijing()
    ingested_at = unix_seconds(collected_at)
    common = common_fields(snapshot, ingested_at)
    records: list[dict[str, Any]] = []
    counts = {"balance_written": 0, "usage_written": 0, "pack_written": 0}

    balance = dict(common)
    balance.update(
        {
            "event_type": "balance",
            "__time__": ingested_at,
            "balance_yuan": snapshot.get("balance_yuan") or 0,
            "real_fee_yuan": snapshot.get("real_fee_yuan") or 0,
            "carry_yuan": snapshot.get("carry_yuan") or 0,
            "owed_yuan": snapshot.get("owed_yuan") or 0,
            "billing_hold": snapshot.get("billing_hold") or 0,
        }
    )
    records.append(balance)
    counts["balance_written"] = 1

    usage = dict(common)
    usage.update(
        {
            "event_type": "usage_snapshot",
            "__time__": ingested_at,
            "general_remain_gb": snapshot.get("general_remain_gb") or 0,
            "general_used_mb": snapshot.get("general_used_mb") or 0,
            "exclusive_remain_gb": snapshot.get("exclusive_remain_gb") or 0,
            "other_used_mb": snapshot.get("other_used_mb") or 0,
            "voice_remain_min": snapshot.get("voice_remain_min") or 0,
            "voice_used_min": snapshot.get("voice_used_min") or 0,
            "sms_remain": snapshot.get("sms_remain") or 0,
            "sms_exceed": snapshot.get("sms_exceed") or 0,
            "flow_warn": snapshot.get("flow_warn") or 0,
            "source_updated_at": snapshot.get("source_updated_at") or "",
        }
    )
    records.append(usage)
    counts["usage_written"] = 1

    for pack in snapshot.get("packs") or []:
        rec = dict(common)
        rec.update({"event_type": "resource_pack", "__time__": ingested_at, **pack})
        records.append(rec)
        counts["pack_written"] += 1
    return records, counts


def fetch_log_record(
    *,
    run_id: str,
    status: str,
    stage: str,
    ingested_at: int,
    snapshot: dict[str, Any] | None = None,
    balance_written: int = 0,
    usage_written: int = 0,
    pack_written: int = 0,
    duration_ms: int = 0,
    error_code: str = "",
    error_message: str = "",
    login_expired: int = 0,
    billing_hold: int = 0,
) -> dict[str, Any]:
    rec = common_fields(snapshot or {}, ingested_at)
    rec.update(
        {
            "event_type": "fetch_log",
            "__time__": ingested_at,
            "run_id": run_id,
            "status": status,
            "stage": stage,
            "balance_written": balance_written,
            "usage_written": usage_written,
            "pack_written": pack_written,
            "duration_ms": duration_ms,
            "error_code": error_code,
            "error_message": sanitize_error(error_message),
            "login_expired": login_expired,
            "billing_hold": billing_hold,
        }
    )
    return rec


def forecast_from_usage(remain_gb: float, used_mb: float, collected_at: datetime | None = None) -> dict[str, Any]:
    collected_at = collected_at or now_beijing()
    day = max(collected_at.day, 1)
    used_gb = used_mb / 1024 if used_mb else 0.0
    avg = used_gb / day if day else 0.0
    remain_days = remain_gb / avg if avg > 0 else None
    exhaust = None
    if remain_days is not None:
        exhaust = (collected_at.date() + timedelta(days=int(remain_days))).isoformat()
    return {
        "avg_gb": round(avg, 2),
        "remain_days": None if remain_days is None else round(remain_days, 1),
        "exhaust_date": exhaust,
        "used_gb": round(used_gb, 2),
        "remain_gb": round(remain_gb, 2),
        "day_of_month": day,
    }
