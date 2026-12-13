"""Utilidades para eventos de API Gateway HTTP API v2 (payload 2.0)."""
from __future__ import annotations

import base64
import json
from decimal import Decimal
from typing import Any

from . import stdwh


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str | None = None):
        super().__init__(code)
        self.status, self.code, self.message = status, code, message


def _default(o: Any):
    if isinstance(o, Decimal):
        return int(o) if o == o.to_integral_value() else float(o)
    if isinstance(o, set):
        return sorted(o)
    raise TypeError(type(o).__name__)


def dumps(data: Any) -> str:
    return json.dumps(data, default=_default, ensure_ascii=False, separators=(",", ":"))


def response(status: int, body: Any = None, headers: dict | None = None) -> dict:
    h = {"content-type": "application/json; charset=utf-8", "cache-control": "no-store"}
    h.update(headers or {})
    return {"statusCode": status, "headers": h, "body": "" if body is None else dumps(body)}


def error(status: int, code: str, message: str | None = None) -> dict:
    body = {"error": code}
    if message:
        body["message"] = message
    return response(status, body)


def raw_body(event: dict) -> bytes:
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        return base64.b64decode(body)
    return body.encode("utf-8") if isinstance(body, str) else bytes(body)


def json_body(event: dict) -> dict:
    raw = raw_body(event)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ApiError(400, "INVALID_JSON") from exc
    if not isinstance(data, dict):
        raise ApiError(400, "INVALID_JSON")
    return data


def headers(event: dict) -> dict[str, str]:
    return stdwh.lower_headers(event.get("headers"))


def route_key(event: dict) -> str:
    return event.get("routeKey") or ""


def path_param(event: dict, name: str) -> str:
    value = (event.get("pathParameters") or {}).get(name)
    if not value:
        raise ApiError(400, "MISSING_PATH_PARAM", name)
    return value


def query(event: dict, name: str, default: str | None = None) -> str | None:
    return (event.get("queryStringParameters") or {}).get(name, default)


def bearer_token(event: dict) -> str | None:
    auth = headers(event).get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    return None


def dispatch(event: dict, routes: dict) -> dict:
    """Ejecuta la función de la ruta y convierte ApiError en respuesta JSON."""
    fn = routes.get(route_key(event))
    if fn is None:
        return error(404, "NOT_FOUND")
    try:
        return fn(event)
    except ApiError as exc:
        return error(exc.status, exc.code, exc.message)
