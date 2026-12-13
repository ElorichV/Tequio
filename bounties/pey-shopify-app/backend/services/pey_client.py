"""Cliente limpio para api.pey.mx con soporte PEY_MODE=mock|live."""
from __future__ import annotations

import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from typing import Any

_NUM_REF_RE = re.compile(r"^[0-9]{1,7}$")


def _gen_num_ref() -> str:
    ref = f"{random.randint(1000000, 9999999)}"
    if not _NUM_REF_RE.match(ref) or ref.strip("0") == "":
        raise ValueError("numRef invalido")
    return ref


def _clean_concept(concept: str) -> str:
    cleaned = re.sub(r"\s+", " ", (concept or "Pago Shopify").strip())
    return (cleaned or "Pago Shopify")[:40]


def _http_json(method: str, url: str, api_key: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Error pey API {exc.code}: {detail}") from exc


def create_qr_or_push(
    *,
    api_key: str,
    bank_account_id: str,
    amount_cents: int,
    concept: str,
    mode: str = "qr",
    phone_number: str = "",
    expiration_seconds: int = 600,
) -> dict[str, Any]:
    num_ref = _gen_num_ref()
    safe_concept = _clean_concept(concept)
    amount_mxn = round(amount_cents / 100.0, 2)
    expires_at = int(time.time()) + expiration_seconds

    if os.environ.get("PEY_MODE", "mock") != "live":
        tag = f"{int(time.time() * 1000)}{random.randint(100, 999)}"
        return {
            "codiQrId": f"qr_shop_mock_{tag}",
            "qrString": f"CODI|PEY_SHOPIFY|{bank_account_id}|{amount_mxn:.2f}|{num_ref}|{concept[:25]}",
            "numRef": num_ref,
            "expiresAt": expires_at,
            "mode": mode,
            "phoneNumber": phone_number,
            "simulated": True,
        }

    base = os.environ.get("PEY_API_BASE_URL", "https://api.pey.mx").rstrip("/")
    if mode == "pn":
        res = _http_json(
            "POST",
            f"{base}/codi/pn",
            api_key,
            {
                "bankAccountId": bank_account_id,
                "amount": amount_mxn,
                "concept": concept[:40],
                "numRef": num_ref,
                "phoneNumber": phone_number,
                "expiration": expiration_seconds,
            },
        )
        return {
            "codiQrId": res.get("codiId") or res.get("id") or res.get("transactionId", ""),
            "qrString": "",
            "numRef": num_ref,
            "expiresAt": expires_at,
            "mode": "pn",
            "simulated": False,
        }

    res = _http_json(
        "POST",
        f"{base}/codi/qr",
        api_key,
        {
            "bankAccountId": bank_account_id,
            "amount": amount_mxn,
            "concept": safe_concept,
            "numRef": num_ref,
            "expiration": expiration_seconds,
            "generateImage": False,
        },
    )
    return {
        "codiQrId": res.get("id") or res.get("codiQrId", ""),
        "qrString": res.get("qrString") or res.get("qrCode", ""),
        "numRef": num_ref,
        "expiresAt": expires_at,
        "mode": "qr",
        "simulated": False,
    }


def fetch_qr_transaction_status(*, api_key: str, codi_qr_id: str) -> dict[str, Any]:
    if os.environ.get("PEY_MODE", "mock") != "live":
        return {"status": "PENDING", "items": [], "simulated": True}
    base = os.environ.get("PEY_API_BASE_URL", "https://api.pey.mx").rstrip("/")
    return _http_json("GET", f"{base}/transaction/codi/qr/{codi_qr_id}", api_key)
