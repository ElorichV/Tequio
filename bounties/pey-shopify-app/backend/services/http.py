"""Utilidades HTTP JSON para Lambdas de API Gateway v2."""
from __future__ import annotations

import base64
import json
from typing import Any


class HttpError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def raw_body(event: dict[str, Any]) -> str:
    raw = event.get("body") or ""
    if event.get("isBase64Encoded") and raw:
        return base64.b64decode(raw).decode("utf-8")
    return raw


def parse_json_body(event: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    raw = raw_body(event)
    if not raw:
        return "", {}
    try:
        return raw, json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HttpError(400, "INVALID_JSON", f"JSON invalido: {exc}") from exc


def headers_lower(event: dict[str, Any]) -> dict[str, str]:
    return {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}


def json_response(status: int, payload: Any) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(payload, ensure_ascii=False, default=str),
    }


def redirect_response(location: str) -> dict[str, Any]:
    return {
        "statusCode": 302,
        "headers": {"Location": location},
        "body": "",
    }
