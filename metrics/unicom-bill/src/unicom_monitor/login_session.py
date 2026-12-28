from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

from unicom_monitor.client import UnicomClient, UnicomError, mask_phone
from unicom_monitor.store_factory import make_state_store


def _work_dir(context: Any | None = None) -> tuple[Any, Path]:
    store = make_state_store(context)
    data_dir = Path(tempfile.mkdtemp(prefix="unicom-login-"))
    os.chmod(data_dir, 0o700)
    store.download(data_dir)
    return store, data_dir


def start_login(phone: str, context: Any | None = None) -> dict[str, Any]:
    phone = str(phone or "").strip()
    if len(phone) != 11 or not phone.isdigit():
        raise UnicomError("请输入 11 位手机号")
    store, data_dir = _work_dir(context)
    client = UnicomClient(phone)
    result = client.send_sms()
    client.save(data_dir, pending=True)
    store.upload(data_dir)
    result["phone_mask"] = mask_phone(phone)
    return result


def complete_captcha(ticket: str = "", rand_str: str = "", result_token: str = "", context: Any | None = None) -> dict[str, Any]:
    store, data_dir = _work_dir(context)
    client = UnicomClient.load(data_dir, pending=True)
    if client is None:
        raise UnicomError("请先输入手机号并开始登录")
    token = result_token.strip()
    if not token:
        if not ticket or not rand_str:
            raise UnicomError("缺少安全验证结果")
        token = client.validate_captcha(ticket, rand_str)
    result = client.send_sms(token)
    client.save(data_dir, pending=True)
    store.upload(data_dir)
    return result


def verify_sms(phone: str, code: str, context: Any | None = None) -> dict[str, Any]:
    store, data_dir = _work_dir(context)
    client = UnicomClient.load(data_dir, pending=True)
    if client is None:
        raise UnicomError("请先请求短信验证码")
    if phone and client.phone and phone != client.phone:
        raise UnicomError("手机号与当前登录会话不一致")
    client.login_with_sms(code)
    pending = data_dir / "pending.json"
    if pending.exists():
        pending.unlink()
    client.save(data_dir, pending=False)
    store.upload(data_dir)
    return {"status": "login_ok", "phone_mask": mask_phone(client.phone)}
