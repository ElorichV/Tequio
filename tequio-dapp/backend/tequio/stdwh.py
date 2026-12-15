"""Standard Webhooks (https://www.standardwebhooks.com) con biblioteca estándar.

Mismo esquema que usa pey. Se prueba contra la biblioteca oficial `standardwebhooks`
en tests/test_stdwh.py, así la Lambda no necesita dependencias empaquetadas.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from typing import Mapping

TOLERANCE_SECONDS = 5 * 60
PREFIX = "whsec_"


class WebhookVerificationError(Exception):
    pass


def _key(secret: str | bytes) -> bytes:
    if isinstance(secret, bytes):
        return secret
    if secret.startswith(PREFIX):
        secret = secret[len(PREFIX):]
    key = base64.b64decode(secret + "==")
    if not key:
        raise ValueError("empty webhook secret")
    return key


def new_secret() -> str:
    return PREFIX + base64.b64encode(secrets.token_bytes(32)).decode()


def lower_headers(headers: Mapping[str, str] | None) -> dict[str, str]:
    return {str(k).lower(): str(v) for k, v in (headers or {}).items()}


def sign(secret: str | bytes, msg_id: str, timestamp: int, body: bytes | str) -> str:
    payload = body.encode() if isinstance(body, str) else bytes(body)
    to_sign = f"{msg_id}.{timestamp}.".encode() + payload
    digest = hmac.new(_key(secret), to_sign, hashlib.sha256).digest()
    return "v1," + base64.b64encode(digest).decode()


def signed_headers(secret: str | bytes, body: bytes | str, msg_id: str | None = None, timestamp: int | None = None) -> dict[str, str]:
    msg_id = msg_id or "msg_" + secrets.token_hex(12)
    timestamp = int(time.time()) if timestamp is None else int(timestamp)
    return {
        "webhook-id": msg_id,
        "webhook-timestamp": str(timestamp),
        "webhook-signature": sign(secret, msg_id, timestamp, body),
    }


def verify(secret: str | bytes, body: bytes | str, headers: Mapping[str, str] | None, now: int | None = None) -> str:
    """Verifica la firma sobre el cuerpo crudo. Devuelve el webhook-id."""
    h = lower_headers(headers)
    msg_id, ts, sig_header = h.get("webhook-id"), h.get("webhook-timestamp"), h.get("webhook-signature")
    if not (msg_id and ts and sig_header):
        raise WebhookVerificationError("missing headers")
    try:
        ts_int = int(float(ts))
    except ValueError as exc:
        raise WebhookVerificationError("invalid timestamp") from exc
    now = int(time.time()) if now is None else now
    if abs(now - ts_int) > TOLERANCE_SECONDS:
        raise WebhookVerificationError("timestamp out of tolerance")
    expected = sign(secret, msg_id, ts_int, body).split(",", 1)[1]
    for candidate in sig_header.split(" "):
        version, _, value = candidate.partition(",")
        if version == "v1" and hmac.compare_digest(value, expected):
            return msg_id
    raise WebhookVerificationError("no matching signature")
