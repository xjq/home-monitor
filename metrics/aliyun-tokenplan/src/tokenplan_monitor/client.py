from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

MODELSTUDIO_VERSION = "2026-02-10"
CREDENTIALS_FILE = "credentials.json"

REGION_ENDPOINTS = {
    "cn-beijing": {
        "modelstudio_host": "modelstudio.cn-beijing.aliyuncs.com",
        "console_gateway": "https://bailian-cs.console.aliyun.com",
        "console_action": "BroadScopeAspnGateway",
    },
    "ap-southeast-1": {
        "modelstudio_host": "modelstudio.ap-southeast-1.aliyuncs.com",
        "console_gateway": "https://modelstudio-cs.console.aliyun.com",
        "console_action": "IntlBroadScopeAspnGateway",
    },
}


class TokenPlanError(RuntimeError):
    def __init__(self, message: str, *, auth_error: bool = False, error_code: str = "") -> None:
        super().__init__(message)
        self.auth_error = auth_error
        self.error_code = error_code


def _canonical_query(query_dict: dict[str, Any] | None) -> str:
    if not query_dict:
        return ""
    items = sorted((str(k), str(v)) for k, v in query_dict.items() if v is not None and v != "")
    return "&".join(
        f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}" for k, v in items
    )


def sign_acs3_headers(
    *,
    access_key_id: str,
    access_key_secret: str,
    host: str,
    method: str,
    path: str,
    action: str,
    version: str,
    query: str = "",
    body: str = "",
    security_token: str = "",
    now_utc: dt.datetime | None = None,
    nonce: str | None = None,
) -> dict[str, str]:
    now = now_utc or dt.datetime.now(dt.timezone.utc)
    date_str = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    sig_nonce = nonce or uuid.uuid4().hex
    body_hash = hashlib.sha256(body.encode("utf-8")).hexdigest()

    headers: dict[str, str] = {
        "host": host,
        "x-acs-action": action,
        "x-acs-content-sha256": body_hash,
        "x-acs-date": date_str,
        "x-acs-signature-nonce": sig_nonce,
        "x-acs-version": version,
    }
    if security_token:
        headers["x-acs-security-token"] = security_token

    signed_names = sorted(headers.keys())
    signed_headers = ";".join(signed_names)
    canonical_headers = "".join(f"{name}:{headers[name]}\n" for name in signed_names)
    canonical_request = "\n".join([method.upper(), path, query, canonical_headers, signed_headers, body_hash])
    string_to_sign = "ACS3-HMAC-SHA256\n" + hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()
    signature = hmac.new(
        access_key_secret.encode("utf-8"),
        string_to_sign.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return {
        **headers,
        "Authorization": f"ACS3-HMAC-SHA256 Credential={access_key_id},SignedHeaders={signed_headers},Signature={signature}",
    }


class TokenPlanClient:
    def __init__(
        self,
        access_key_id: str,
        access_key_secret: str,
        *,
        security_token: str = "",
        region: str = "cn-beijing",
        account_label: str = "quanxi",
        timeout: int = 20,
    ) -> None:
        self.access_key_id = access_key_id.strip()
        self.access_key_secret = access_key_secret.strip()
        self.security_token = security_token.strip()
        self.region = (region or "cn-beijing").strip()
        self.account_label = (account_label or "quanxi").strip()
        self.timeout = timeout
        self._cli_token: str = ""

        endpoints = REGION_ENDPOINTS.get(self.region) or REGION_ENDPOINTS["cn-beijing"]
        self.modelstudio_host = endpoints["modelstudio_host"]
        self.console_gateway = endpoints["console_gateway"]
        self.console_action = endpoints["console_action"]

    @classmethod
    def load(cls, data_dir: str | Path) -> TokenPlanClient | None:
        path = Path(data_dir) / CREDENTIALS_FILE
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise TokenPlanError(f"凭据文件解析失败: {exc}", auth_error=True, error_code="login_expired") from exc
        ak = str(payload.get("access_key_id") or "").strip()
        sk = str(payload.get("access_key_secret") or "").strip()
        if not ak or not sk:
            return None
        return cls(
            ak,
            sk,
            security_token=str(payload.get("security_token") or ""),
            region=str(payload.get("region") or "cn-beijing"),
            account_label=str(payload.get("account_label") or "quanxi"),
        )

    def save(self, data_dir: str | Path) -> Path:
        target_dir = Path(data_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / CREDENTIALS_FILE
        payload = {
            "access_key_id": self.access_key_id,
            "access_key_secret": self.access_key_secret,
            "region": self.region,
            "account_label": self.account_label,
        }
        if self.security_token:
            payload["security_token"] = self.security_token
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.chmod(path, 0o600)
        return path

    def _call_openapi(
        self,
        *,
        method: str,
        path: str,
        action: str,
        version: str = MODELSTUDIO_VERSION,
        query_dict: dict[str, Any] | None = None,
        body: str = "",
    ) -> dict[str, Any]:
        query = _canonical_query(query_dict)
        headers = sign_acs3_headers(
            access_key_id=self.access_key_id,
            access_key_secret=self.access_key_secret,
            security_token=self.security_token,
            host=self.modelstudio_host,
            method=method,
            path=path,
            action=action,
            version=version,
            query=query,
            body=body,
        )
        url = f"https://{self.modelstudio_host}{path}" + (f"?{query}" if query else "")
        data_bytes = body.encode("utf-8") if body else (b"" if method.upper() == "POST" else None)
        req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            auth_fail = exc.code in (401, 403) or any(
                key in detail for key in ("InvalidAccessKeyId", "SignatureDoesNotMatch", "NoPermission", "Forbidden")
            )
            raise TokenPlanError(
                f"{action} 请求失败 (HTTP {exc.code}): {detail}",
                auth_error=auth_fail,
                error_code="login_expired" if auth_fail else "upstream_error",
            ) from exc
        except TimeoutError as exc:
            raise TokenPlanError(f"{action} 请求超时", error_code="upstream_timeout") from exc
        except urllib.error.URLError as exc:
            reason = str(exc.reason)
            if "timed out" in reason.lower():
                raise TokenPlanError(f"{action} 请求超时", error_code="upstream_timeout") from exc
            raise TokenPlanError(f"{action} 网络异常: {reason}", error_code="upstream_error") from exc
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise TokenPlanError(f"{action} 响应非合法 JSON", error_code="parse_error") from exc

    def ensure_cli_token(self, force_refresh: bool = False) -> str:
        if self._cli_token and not force_refresh:
            return self._cli_token
        resp = self._call_openapi(
            method="POST",
            path="/modelstudio/cli/generateAccessToken",
            action="GenerateCLIAccessToken",
        )
        token = str(resp.get("cliAccessToken") or "").strip()
        if not token:
            raise TokenPlanError("GenerateCLIAccessToken 未返回有效令牌", auth_error=True, error_code="login_expired")
        self._cli_token = token
        return token

    def call_console(self, api: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
        token = self.ensure_cli_token()
        payload = {
            "Api": api,
            "V": "1.0",
            "Data": {
                **(data or {}),
                "cornerstoneParam": {
                    "protocol": "V2",
                    "console": "ONE_CONSOLE",
                    "productCode": "p_efm",
                    "switchUserType": 3,
                    "consoleSite": "BAILIAN_ALIYUN",
                },
            },
        }
        encoded = urllib.parse.urlencode({"params": json.dumps(payload), "region": self.region}).encode("utf-8")
        url = (
            f"{self.console_gateway}/cli/api.json"
            f"?action={self.console_action}&product=sfm_bailian&api={urllib.parse.quote(api, safe='')}"
        )
        req = urllib.request.Request(
            url,
            data=encoded,
            headers={
                "Accept": "*/*",
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Bearer {token}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            auth_fail = exc.code in (401, 403)
            raise TokenPlanError(
                f"百炼控制台接口失败 (HTTP {exc.code}): {detail}",
                auth_error=auth_fail,
                error_code="login_expired" if auth_fail else "upstream_error",
            ) from exc
        except TimeoutError as exc:
            raise TokenPlanError(f"百炼控制台接口超时: {api}", error_code="upstream_timeout") from exc
        except urllib.error.URLError as exc:
            reason = str(exc.reason)
            if "timed out" in reason.lower():
                raise TokenPlanError(f"百炼控制台接口超时: {api}", error_code="upstream_timeout") from exc
            raise TokenPlanError(f"百炼控制台网络异常: {reason}", error_code="upstream_error") from exc

        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise TokenPlanError(f"百炼控制台返回非 JSON: {api}", error_code="parse_error") from exc

        outer = parsed.get("data") if isinstance(parsed, dict) else None
        if not isinstance(outer, dict):
            raise TokenPlanError(f"百炼控制台返回结构异常: {api}", error_code="parse_error")
        if outer.get("success") is False:
            err_code = str(outer.get("errorCode") or "")
            err_msg = str(outer.get("errorMsg") or err_code or "接口调用失败")
            auth_fail = any(flag in err_code for flag in ("NotLogined", "NotAuthorised", "Unauthorized", "Forbidden"))
            raise TokenPlanError(
                f"百炼控制台鉴权或接口失败 ({err_code}): {err_msg}",
                auth_error=auth_fail,
                error_code="login_expired" if auth_fail else "upstream_error",
            )
        inner = outer.get("DataV2", {}).get("data")
        if not isinstance(inner, dict):
            raise TokenPlanError(f"百炼控制台缺少 DataV2.data: {api}", error_code="parse_error")
        if inner.get("success") is False:
            code = str(inner.get("code") or "")
            msg = str(inner.get("msg") or code or "业务返回失败")
            raise TokenPlanError(f"TokenPlan 接口返回失败 ({code}): {msg}", error_code="upstream_error")
        return inner.get("data") if isinstance(inner.get("data"), dict) else {}

    def fetch_subscription(self) -> dict[str, Any]:
        return self.call_console("zeldaHttp.apikeyMgr./tokenplan/personal/api/v2/subscription")

    def fetch_usage(self) -> dict[str, Any]:
        return self.call_console("zeldaHttp.apikeyMgr./tokenplan/personal/api/v2/usage")

    def fetch_addon_summary(self) -> dict[str, Any]:
        return self.call_console("zeldaHttp.apikeyMgr./tokenplan/personal/api/v2/addon/summary")

    def fetch_addon_list(self) -> dict[str, Any]:
        return self.call_console("zeldaHttp.apikeyMgr./tokenplan/personal/api/v2/addon/list")

    def fetch_billing_overview(self, bill_month: str) -> dict[str, Any]:
        resp = self._call_openapi(
            method="GET",
            path="/modelstudio/billing/overview",
            action="GetBillingOverview",
            query_dict={
                "locale": "zh-CN",
                "regionId": self.region,
                "billMonth": bill_month,
                "groupBy": json.dumps([{"code": "FEE_TYPE"}]),
                "topNum": "10",
                "zeroFilter": "false",
            },
        )
        return resp.get("data") if isinstance(resp.get("data"), dict) else {}
