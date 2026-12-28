import base64
import json
import os
import sys
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from unicom_monitor.login_session import complete_captcha, start_login, verify_sms  # noqa: E402
from unicom_monitor.mapping import sanitize_error  # noqa: E402
from unicom_monitor.panel import build_panel  # noqa: E402
from unicom_monitor.store_factory import make_log_store  # noqa: E402

STATIC_DIR = ROOT / "dashboard" / "static"
TOKEN = os.environ.get("DASHBOARD_TOKEN", "")


def _headers(event: dict) -> dict:
    raw = event.get("headers") or {}
    return {str(k).lower(): str(v) for k, v in raw.items()}


def _query(event: dict) -> dict:
    params = event.get("queryParameters") or {}
    if params:
        return {str(k): str(v) for k, v in params.items()}
    return {}


def _is_https(event: dict) -> bool:
    headers = _headers(event)
    proto = headers.get("x-forwarded-proto") or headers.get("x-forwarded-protocol") or ""
    return proto.split(",")[0].strip().lower() == "https"


def _is_public_static(path: str) -> bool:
    return path in ("/app.js", "/style.css") or path.endswith((".js", ".css"))


def _authorized(event: dict) -> bool:
    if not TOKEN:
        return True
    headers = _headers(event)
    query = _query(event)
    auth = headers.get("authorization", "")
    cookie = headers.get("cookie", "")
    if auth == f"Bearer {TOKEN}":
        return True
    if query.get("token") == TOKEN:
        return True
    if f"dashboard_token={TOKEN}" in cookie:
        return True
    return False


def _body(event: dict) -> dict:
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        parsed = parse_qs(raw)
        return {k: v[0] for k, v in parsed.items()}


def _response(status: int, body, content_type: str = "application/json; charset=utf-8", extra_headers: dict | None = None):
    headers = {
        "Content-Type": content_type,
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if extra_headers:
        headers.update(extra_headers)
    payload = json.dumps(body, ensure_ascii=False) if isinstance(body, (dict, list)) else body
    return {"statusCode": status, "headers": headers, "isBase64Encoded": False, "body": payload}


def _static(path: str):
    rel = "index.html" if path in ("", "/") else path.lstrip("/")
    target = (STATIC_DIR / rel).resolve()
    if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
        return _response(404, {"error": "not found"})
    if not target.exists() or not target.is_file():
        return _response(404, {"error": "not found"})
    types = {
        ".html": "text/html; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
    }
    return _response(200, target.read_text(encoding="utf-8"), types.get(target.suffix.lower(), "text/plain; charset=utf-8"))


def handler(event, context):
    if isinstance(event, (bytes, bytearray)):
        event = json.loads(event.decode("utf-8"))
    elif isinstance(event, str):
        event = json.loads(event)

    path = event.get("requestContext", {}).get("http", {}).get("path") or event.get("rawPath") or "/"
    method = (event.get("requestContext", {}).get("http", {}).get("method") or "GET").upper()
    query = _query(event)

    if path in ("/healthz", "/api/healthz"):
        return _response(200, {"ok": True})

    if method == "GET" and _is_public_static(path):
        return _static(path)

    if not _authorized(event):
        if path.startswith("/api/"):
            return _response(401, {"error": "未授权"})
        return _response(
            401,
            "<!doctype html><meta charset='utf-8'><title>需要访问口令</title><p>请在地址后加上 ?token=访问口令</p>",
            "text/html; charset=utf-8",
        )

    extra = {}
    if TOKEN and query.get("token") == TOKEN:
        secure = "; Secure" if _is_https(event) else ""
        extra["Set-Cookie"] = f"dashboard_token={TOKEN}; Path=/; HttpOnly{secure}; SameSite=Lax"

    try:
        if path == "/api/panel" and method == "GET":
            return _response(200, build_panel(make_log_store(context)), extra_headers=extra)
        if path == "/api/login/start" and method == "POST":
            phone = str(_body(event).get("phone") or "").strip()
            return _response(200, start_login(phone, context), extra_headers=extra)
        if path == "/api/login/captcha" and method == "POST":
            body = _body(event)
            result = complete_captcha(
                ticket=str(body.get("ticket") or ""),
                rand_str=str(body.get("rand_str") or body.get("randstr") or ""),
                result_token=str(body.get("result_token") or ""),
                context=context,
            )
            return _response(200, result, extra_headers=extra)
        if path == "/api/login/verify" and method == "POST":
            body = _body(event)
            phone = str(body.get("phone") or "").strip()
            code = str(body.get("code") or "").strip()
            if not code:
                return _response(400, {"error": "缺少验证码"})
            result = verify_sms(phone, code, context)
            from unicom_monitor.collector import collect_once

            collect_once(context)
            return _response(200, result, extra_headers=extra)
        if method == "GET":
            resp = _static(path)
            if extra and isinstance(resp, dict):
                resp["headers"].update(extra)
            return resp
        return _response(405, {"error": "method not allowed"})
    except Exception as exc:  # noqa: BLE001
        return _response(500, {"error": sanitize_error(str(exc))})
