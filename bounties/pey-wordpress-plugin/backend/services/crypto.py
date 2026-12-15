"""Verificacion HMAC-SHA256 para WordPress, Standard Webhooks de pey y secretos SSM."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

import boto3

_REPLAY_WINDOW_SECONDS = 300


def _ssm():
    return boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def put_secret(site_id: str, key: str, value: str) -> str:
    prefix = os.environ.get("SSM_PREFIX", "/wp-codi-bounty")
    name = f"{prefix}/sites/{site_id}/{key}"
    _ssm().put_parameter(Name=name, Value=value, Type="SecureString", Overwrite=True)
    return name


def get_secret(site_id: str, key: str) -> str:
    prefix = os.environ.get("SSM_PREFIX", "/wp-codi-bounty")
    name = f"{prefix}/sites/{site_id}/{key}"
    try:
        resp = _ssm().get_parameter(Name=name, WithDecryption=True)
        return resp["Parameter"]["Value"]
    except Exception:
        return ""


def sign_wp_payload(secret: str, timestamp: int | str, body: str) -> str:
    msg = f"{timestamp}.{body}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_wp_signature(secret: str, timestamp_str: str, body: str, signature: str) -> bool:
    if not secret or not timestamp_str or not signature:
        return False
    try:
        ts = int(timestamp_str)
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > _REPLAY_WINDOW_SECONDS:
        return False
    expected = sign_wp_payload(secret, ts, body)
    return hmac.compare_digest(expected, signature.strip().lower())


def sign_standard_webhook(secret_b64: str, msg_id: str, ts: int, body: str) -> dict[str, str]:
    raw_secret = secret_b64.removeprefix("whsec_")
    key = base64.b64decode(raw_secret + "=" * (-len(raw_secret) % 4))
    to_sign = f"{msg_id}.{ts}.{body}".encode("utf-8")
    sig = base64.b64encode(hmac.new(key, to_sign, hashlib.sha256).digest()).decode("ascii")
    return {
        "webhook-id": msg_id,
        "webhook-timestamp": str(ts),
        "webhook-signature": f"v1,{sig}",
    }


def verify_standard_webhook(secret_b64: str, headers: dict[str, str], body: str) -> dict:
    lowered = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    msg_id = lowered.get("webhook-id", "")
    ts_str = lowered.get("webhook-timestamp", "")
    sig_header = lowered.get("webhook-signature", "")
    if not (msg_id and ts_str and sig_header):
        raise ValueError("Missing standard webhook headers")
    try:
        ts = int(float(ts_str))
    except ValueError as exc:
        raise ValueError("Invalid webhook timestamp") from exc
    if abs(int(time.time()) - ts) > _REPLAY_WINDOW_SECONDS:
        raise ValueError("Webhook timestamp out of tolerance")
    raw_secret = secret_b64.removeprefix("whsec_")
    key = base64.b64decode(raw_secret + "=" * (-len(raw_secret) % 4))
    expected = base64.b64encode(
        hmac.new(key, f"{msg_id}.{ts}.{body}".encode("utf-8"), hashlib.sha256).digest()
    ).decode("ascii")
    for candidate in sig_header.split(" "):
        version, _, sig_val = candidate.partition(",")
        if version == "v1" and hmac.compare_digest(sig_val, expected):
            return json.loads(body)
    raise ValueError("Invalid standard webhook signature")
