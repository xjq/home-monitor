from __future__ import annotations

import base64
import http.cookiejar
import json
import random
import string
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

BASE = "https://m.client.10010.com"
BASE_WEB = f"{BASE}/login-web"
APP_UA = (
    "ChinaUnicom4.x/13.1 CFNetwork/1410 iOS/17.0 "
    "unicom{version:iphone_c@13.1000}"
)
LOGIN_RSA_KEY = """-----BEGIN PUBLIC KEY-----
MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDc+CZK9bBA9IU+gZUOc6FUGu7yO
9WpTNB0PzmgFBh96Mg1WrovD1oqZ+eIF4LjvxKXGOdI79JRdve9NPhQo07+uqGQgE
4imwNnRx7PFtCRryiIEcUoavuNtuRVoBAm6qdB0SrctgaqGfLgKvZHOnwTjyNqjBUx
zMeQlEC2czEMSwIDAQAB
-----END PUBLIC KEY-----"""
CAPTCHA_APP_ID = "195809716"
SESSION_FILE = "session.json"
PENDING_FILE = "pending.json"


class UnicomError(RuntimeError):
    pass


def rsa_encrypt(value: str) -> str:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    key = serialization.load_pem_public_key(LOGIN_RSA_KEY.encode())
    encrypted = key.encrypt(value.encode("utf-8"), padding.PKCS1v15())
    return urllib.parse.quote(base64.b64encode(encrypted).decode(), safe="")


def new_device_id() -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=16))


def mask_phone(phone: str) -> str:
    text = str(phone or "")
    if len(text) == 11 and text.isdigit():
        return f"{text[:3]}****{text[-4:]}"
    return text


def _as_dict(text: str, what: str) -> dict[str, Any]:
    try:
        payload = json.loads(text)
    except Exception as exc:
        raise UnicomError(f"{what}接口返回非 JSON") from exc
    if not isinstance(payload, dict):
        raise UnicomError(f"{what}接口返回异常，登录可能已失效")
    return payload


def _success(code: Any) -> bool:
    return str(code or "").strip() in {"0", "0000", "00", "success"}


def captcha_required(payload: dict[str, Any]) -> bool:
    code = str(payload.get("code") or payload.get("rsp_code") or "")
    message = str(payload.get("dsc") or payload.get("desc") or payload.get("message") or "")
    if code in {"ECS99998", "ECS99999", "ECS1164"}:
        return True
    return "图形验证码" in message or "安全验证" in message or "ECS1164" in message


class UnicomClient:
    def __init__(self, phone: str = "", device_id: str | None = None) -> None:
        self.phone = str(phone or "").strip()
        self.device_id = device_id or new_device_id()
        self.cookie_jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookie_jar))
        self.token_online = ""
        self.desmobile = ""
        self.challenge_mobile = ""
        self.result_token = ""

    def cookie_header(self) -> str:
        return "; ".join(f"{c.name}={c.value}" for c in self.cookie_jar)

    def to_state(self) -> dict[str, Any]:
        return {
            "phone": self.phone,
            "device_id": self.device_id,
            "token_online": self.token_online,
            "desmobile": self.desmobile,
            "challenge_mobile": self.challenge_mobile,
            "result_token": self.result_token,
            "cookies": [
                {"name": c.name, "value": c.value, "domain": c.domain, "path": c.path}
                for c in self.cookie_jar
            ],
        }

    @classmethod
    def from_state(cls, state: dict[str, Any]) -> "UnicomClient":
        client = cls(str(state.get("phone") or ""), device_id=str(state.get("device_id") or "") or None)
        client.token_online = str(state.get("token_online") or "")
        client.desmobile = str(state.get("desmobile") or "")
        client.challenge_mobile = str(state.get("challenge_mobile") or "")
        client.result_token = str(state.get("result_token") or "")
        for item in state.get("cookies") or []:
            domain = str(item.get("domain") or "")
            client.cookie_jar.set_cookie(
                http.cookiejar.Cookie(
                    version=0,
                    name=str(item.get("name") or ""),
                    value=str(item.get("value") or ""),
                    port=None,
                    port_specified=False,
                    domain=domain,
                    domain_specified=bool(domain),
                    domain_initial_dot=domain.startswith("."),
                    path=str(item.get("path") or "/"),
                    path_specified=True,
                    secure=True,
                    expires=None,
                    discard=True,
                    comment=None,
                    comment_url=None,
                    rest={},
                    rfc2109=False,
                )
            )
        return client

    def save(self, data_dir: str | Path, pending: bool = False) -> None:
        path = Path(data_dir) / (PENDING_FILE if pending else SESSION_FILE)
        path.write_text(json.dumps(self.to_state(), ensure_ascii=False), encoding="utf-8")
        path.chmod(0o600)

    @classmethod
    def load(cls, data_dir: str | Path, pending: bool = False) -> "UnicomClient | None":
        path = Path(data_dir) / (PENDING_FILE if pending else SESSION_FILE)
        if not path.exists():
            return None
        return cls.from_state(json.loads(path.read_text(encoding="utf-8")))

    def _base_params(self) -> dict[str, str]:
        return {
            "version": "iphone_c@13.1000",
            "currentVersion": "iphone_c@13.1000",
            "deviceId": self.device_id,
            "deviceCode": self.device_id,
            "deviceModel": "iPhone14,3",
            "deviceOS": "ios16.0",
            "netWay": "Wifi",
            "deviceBrand": "iPhone",
            "pip": "127.0.0.1",
            "reqtime": str(int(time.time() * 1000)),
        }

    def _request(
        self,
        url: str,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
        timeout: int = 20,
        method: str | None = None,
    ) -> str:
        hdrs = {"User-Agent": APP_UA}
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method or ("POST" if data else "GET"))
        try:
            with self.opener.open(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            raise UnicomError(f"联通接口 HTTP {exc.code}") from exc
        except Exception as exc:
            raise UnicomError(f"联通接口请求失败: {exc}") from exc

    def _post_form(self, url: str, data: dict[str, str], timeout: int = 20) -> dict[str, Any]:
        body = urllib.parse.urlencode(data).encode()
        text = self._request(url, body, {"Content-Type": "application/x-www-form-urlencoded"}, timeout)
        return _as_dict(text, url.rsplit("/", 1)[-1])

    def _post_json(self, url: str, payload: dict[str, Any], headers: dict[str, str] | None = None) -> dict[str, Any]:
        hdrs = {"Content-Type": "application/json"}
        if headers:
            hdrs.update(headers)
        text = self._request(url, json.dumps(payload).encode(), hdrs)
        return _as_dict(text, url.rsplit("/", 1)[-1])

    def send_sms(self, result_token: str = "") -> dict[str, Any]:
        if not self.phone:
            raise UnicomError("缺少手机号")
        data = {
            **self._base_params(),
            "resultToken": result_token or "",
            "loginCodeLen": "6",
            "mobile": rsa_encrypt(self.phone),
            "requestLoginCurrentAccount": self.phone,
            "msg_type": "",
            "ios_open": "1",
        }
        payload = self._post_form(f"{BASE}/mobileService/sendRadomNum.htm", data)
        if captcha_required(payload) and not result_token:
            self.challenge_mobile = str(payload.get("mobile") or "")
            if not self.challenge_mobile:
                raise UnicomError("需要安全验证，但联通没有返回验证参数")
            return {
                "status": "captcha_required",
                "challenge_mobile": self.challenge_mobile,
                "captcha_app_id": CAPTCHA_APP_ID,
                "message": str(payload.get("dsc") or payload.get("desc") or "请完成联通安全验证"),
            }
        if _success(payload.get("code") or payload.get("rsp_code")):
            self.result_token = result_token or self.result_token
            return {"status": "sms_sent", "message": "验证码已发送"}
        message = str(payload.get("dsc") or payload.get("desc") or payload.get("message") or "发送失败")
        if result_token and ("频繁" in message or "已发送" in message or "拦截" in message):
            return {"status": "sms_sent", "message": "验证码已发送，请查看手机短信"}
        raise UnicomError(message)

    def validate_captcha(self, ticket: str, rand_str: str) -> str:
        if not self.challenge_mobile:
            raise UnicomError("请先开始登录并完成安全验证")
        payload = self._post_json(
            f"{BASE_WEB}/v1/chartCaptcha/validateTencentCaptcha",
            {
                "seq": uuid.uuid4().hex,
                "captchaType": "10",
                "mobile": self.challenge_mobile,
                "ticket": ticket,
                "randStr": rand_str,
                "imei": self.device_id,
            },
            {
                "Origin": "https://img.client.10010.com",
                "Referer": "https://img.client.10010.com/loginRisk/index.html",
            },
        )
        if not _success(payload.get("code")):
            raise UnicomError(str(payload.get("desc") or payload.get("message") or "安全验证失败"))
        token = str(((payload.get("data") or {}) if isinstance(payload.get("data"), dict) else {}).get("resultToken") or "")
        if not token:
            raise UnicomError("安全验证通过，但没有返回校验结果")
        self.result_token = token
        return token

    def login_with_sms(self, code: str) -> dict[str, str]:
        code = str(code or "").strip()
        if not code:
            raise UnicomError("短信验证码不能为空")
        data = {
            **self._base_params(),
            "yw_code": "",
            "loginStyle": "0",
            "mobile": rsa_encrypt(self.phone),
            "isRemberPwd": "true",
            "password": rsa_encrypt(code),
            "keyVersion": "",
            "provinceChanel": "general",
            "voice_code": "",
            "appId": "ChinaunicomMobileBusiness",
            "voiceoff_flag": "1",
            "timestamp": time.strftime("%Y%m%d%H%M%S"),
            "requestLoginCurrentAccount": self.phone,
            "loginCodeLen": "6",
        }
        payload = self._post_form(f"{BASE}/mobileService/radomLogin.htm", data)
        token = str(payload.get("token_online") or "")
        if not token or not _success(payload.get("code")):
            raise UnicomError(str(payload.get("dsc") or payload.get("message") or "短信登录未成功"))
        self.token_online = token
        self.desmobile = str(payload.get("desmobile") or self.phone)
        self.keep_alive()
        return {"token_online": self.token_online, "desmobile": self.desmobile, "device_id": self.device_id}

    def keep_alive(self) -> bool:
        if not self.token_online:
            return False
        payload = self._post_form(
            f"{BASE}/mobileService/onLine.htm",
            {
                **self._base_params(),
                "token_online": self.token_online,
                "encmobile": self.desmobile or self.phone,
            },
        )
        if _success(payload.get("code")) and payload.get("token_online"):
            self.token_online = str(payload["token_online"])
            self.desmobile = str(payload.get("desmobile") or self.desmobile)
            return True
        return False

    def fetch_balance(self) -> dict[str, Any]:
        text = self._request(
            f"{BASE}/servicequerybusiness/balancenew/accountBalancenew.htm",
            b"",
            {"Referer": "https://img.client.10010.com/", "Cookie": self.cookie_header()},
            method="POST",
        )
        payload = _as_dict(text, "余额")
        if not _success(payload.get("code")):
            raise UnicomError(f"余额接口拒绝: {payload.get('code')} {payload.get('msg') or payload.get('desc') or ''}")
        flat: dict[str, Any] = {}
        if isinstance(payload.get("data"), dict):
            flat.update(payload["data"])
        flat.update({k: v for k, v in payload.items() if k not in ("data", "code", "msg", "desc")})
        return {k: v for k, v in flat.items() if v not in ("--", "")}

    def fetch_usage(self) -> dict[str, Any]:
        text = self._request(
            "https://mxx.client.10010.com/servicequerybusiness/operationservice/queryOcsPackageFlowLeftContentRevisedInJune",
            urllib.parse.urlencode(
                {
                    "duanlianjieabc": "",
                    "channelCode": "",
                    "serviceType": "",
                    "saleChannel": "",
                    "externalSources": "",
                    "contactCode": "",
                    "ticket": "",
                    "ticketPhone": "",
                    "ticketChannel": "",
                    "mobile1": "",
                    "language": "chinese",
                }
            ).encode(),
            {
                "Origin": "https://imgxx.client.10010.com",
                "Referer": "https://imgxx.client.10010.com/",
                "Cookie": self.cookie_header(),
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        payload = _as_dict(text, "余量")
        if payload.get("code") not in (None, "", "0000", "0") and not payload.get("resources"):
            raise UnicomError(f"余量接口拒绝: {payload.get('code')}")
        return payload

    def fetch_plan(self) -> dict[str, Any]:
        text = self._request(
            "https://mxx.client.10010.com/servicequerybusiness/queryPackage/myPackage",
            urllib.parse.urlencode(
                {
                    "duanlianjieabc": "",
                    "channelCode": "",
                    "serviceType": "",
                    "saleChannel": "",
                    "externalSources": "",
                    "contactCode": "",
                    "ticket": "",
                    "ticketPhone": "",
                    "ticketChannel": "XCXWDTC",
                    "language": "chinese",
                }
            ).encode(),
            {
                "Origin": "https://imgxx.client.10010.com",
                "Referer": "https://imgxx.client.10010.com/",
                "Cookie": self.cookie_header(),
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        payload = _as_dict(text, "套餐")
        data = payload.get("data")
        return data if isinstance(data, dict) else {}

    def fetch_overview(self) -> dict[str, Any]:
        if not self.desmobile:
            return {}
        url = (
            f"{BASE}/mobileserviceimportant/home/queryUserInfoSeven"
            f"?desmobile={urllib.parse.quote(self.desmobile)}&version=iphone_c@13.1000&showType=01"
        )
        try:
            return _as_dict(self._request(url), "总览")
        except UnicomError:
            return {}
