from __future__ import annotations

import os
from typing import Any


def load_credentials(context: Any | None = None) -> tuple[str, str, str]:
    creds = getattr(context, "credentials", None) if context is not None else None
    if creds is not None:
        access_key_id = getattr(creds, "access_key_id", "") or getattr(creds, "accessKeyId", "")
        access_key_secret = getattr(creds, "access_key_secret", "") or getattr(creds, "accessKeySecret", "")
        security_token = getattr(creds, "security_token", "") or getattr(creds, "securityToken", "")
        if access_key_id and access_key_secret:
            return str(access_key_id), str(access_key_secret), str(security_token or "")
    access_key_id = os.environ.get("ALIBABA_CLOUD_ACCESS_KEY_ID") or os.environ.get("ACCESS_KEY_ID") or ""
    access_key_secret = os.environ.get("ALIBABA_CLOUD_ACCESS_KEY_SECRET") or os.environ.get("ACCESS_KEY_SECRET") or ""
    security_token = os.environ.get("ALIBABA_CLOUD_SECURITY_TOKEN") or os.environ.get("SECURITY_TOKEN") or ""
    if not access_key_id or not access_key_secret:
        raise RuntimeError("缺少阿里云访问凭证")
    return access_key_id, access_key_secret, security_token
