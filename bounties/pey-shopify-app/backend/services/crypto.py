"""Validacion HMAC de Shopify OAuth/Webhooks, Session Tokens JWT HS256, Standard Webhooks y SSM."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from urllib.parse import urlparse

import boto3

_REPLAY_WINDOW_SECONDS = 300


def _ssm():
    return boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def _shop_slug(shop_domain: str) -> str:
    return shop_domain.replace(".", "_").replace("/", "_")


def put_secret(shop_domain: str, key: str, value: str) -> str:
    prefix = os.environ.get("SSM_PREFIX", "/shopify-codi-bounty")
    name = f"{prefix}/shops/{_shop_slug(shop_domain)}/{key}"
    _ssm().put_parameter(Name=name, Value=value, Type="SecureString", Overwrite=True)
    return name


def get_secret(shop_domain: str, key: str) -> str:
    prefix = os.environ.get("SSM_PREFIX", "/shopify-codi-bounty")
    name = f"{prefix}/shops/{_shop_slug(shop_domain)}/{key}"
    try:
        return _ssm().get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]
    except Exception:
        return ""


def delete_shop_secrets(shop_domain: str) -> None:
    prefix = os.environ.get("SSM_PREFIX", "/shopify-codi-bounty")
    for key in ("access-token", "pey-api-key", "pey-webhook-secret"):
        name = f"{prefix}/shops/{_shop_slug(shop_domain)}/{key}"
        try:
            _ssm().delete_parameter(Name=name)
        except Exception:
            pass


def get_app_secret(key: str, env_fallback: str) -> str:
    if os.environ.get(env_fallback):
        return os.environ[env_fallback]
    prefix = os.environ.get("SSM_PREFIX", "/shopify-codi-bounty")
    try:
        return _ssm().get_parameter(Name=f"{prefix}/app/{key}", WithDecryption=True)["Parameter"]["Value"]
    except Exception:
        return ""


def verify_shopify_oauth_hmac(params: dict[str, str], api_secret: str) -> bool:
    received = params.get("hmac", "")
    if not received or not api_secret:
        return False
    pairs = []
    for k in sorted(params.keys()):
        if k in ("hmac", "signature"):
            continue
        pairs.append(f"{k}={params[k]}")
    msg = "&".join(pairs).encode("utf-8")
    digest = hmac.new(api_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, received.lower())


def verify_shopify_webhook_hmac(raw_body: str, header_hmac: str, api_secret: str) -> bool:
    if not header_hmac or not api_secret:
        return False
    digest = hmac.new(api_secret.encode("utf-8"), raw_body.encode("utf-8"), hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, header_hmac.strip())


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def verify_shopify_session_jwt(token: str, api_secret: str, expected_aud: str = "") -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("JWT malformado")
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(api_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(expected_sig, _b64url_decode(sig_b64)):
        raise ValueError("Firma JWT invalida")
    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    now = int(time.time())
    if int(payload.get("exp") or 0) < now - 10:
        raise ValueError("JWT expirado")
    if int(payload.get("nbf") or 0) > now + 10:
        raise ValueError("JWT aun no valido")
    if expected_aud and payload.get("aud") != expected_aud:
        raise ValueError("Audience JWT invalido")
    dest = str(payload.get("dest") or "")
    shop_domain = urlparse(dest).hostname or dest.replace("https://", "").split("/")[0]
    if not shop_domain:
        raise ValueError("JWT sin dest")
    payload["shopDomain"] = shop_domain
    return payload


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
