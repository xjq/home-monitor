import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from web_panel.aggregator import build_panel  # noqa: E402
from web_panel.power import sanitize_error  # noqa: E402
from web_panel.store_factory import make_log_stores  # noqa: E402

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
    return path in ("/app.js", "/style.css") or path.endswith((".js", ".css", ".svg"))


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


def _response(status: int, body, content_type: str = "application/json; charset=utf-8", extra_headers: dict | None = None):
    headers = {
        "Content-Type": content_type,
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if extra_headers:
        headers.update(extra_headers)
    payload = json.dumps(body, ensure_ascii=False) if isinstance(body, (dict, list)) else body
    return {
        "statusCode": status,
        "headers": headers,
        "isBase64Encoded": False,
        "body": payload,
    }


def _static(path: str):
    rel = "index.html" if path in ("", "/") else path.lstrip("/")
    target = (STATIC_DIR / rel).resolve()
    if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
        return _response(404, {"error": "not found"})
    if not target.exists() or not target.is_file():
        return _response(404, {"error": "not found"})
    suffix = target.suffix.lower()
    types = {
        ".html": "text/html; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".svg": "image/svg+xml",
    }
    return _response(200, target.read_text(encoding="utf-8"), types.get(suffix, "text/plain; charset=utf-8"))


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
            "<!doctype html><meta charset='utf-8'><title>需要访问口令</title>"
            "<p>请在地址后加上 ?token=访问口令</p>",
            "text/html; charset=utf-8",
        )

    extra = {}
    if TOKEN and query.get("token") == TOKEN:
        secure = "; Secure" if _is_https(event) else ""
        extra["Set-Cookie"] = f"dashboard_token={TOKEN}; Path=/; HttpOnly{secure}; SameSite=Lax"

    try:
        if path == "/api/panel" and method == "GET":
            power_store, unicom_store, tokenplan_store = make_log_stores(context)
            return _response(200, build_panel(power_store, unicom_store, tokenplan_store), extra_headers=extra)
        if method == "GET":
            resp = _static(path)
            if extra and isinstance(resp, dict):
                resp["headers"].update(extra)
            return resp
        return _response(405, {"error": "method not allowed"})
    except Exception as exc:  # noqa: BLE001
        return _response(500, {"error": sanitize_error(str(exc))})
