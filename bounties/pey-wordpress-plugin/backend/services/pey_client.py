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
    cleaned = re.sub(r"\s+", " ", (concept or "Pago CoDi").strip())
    return (cleaned or "Pago CoDi")[:40]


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


def create_codi_charge(
    *,
    api_key: str,
    bank_account_id: str,
    amount_cents: int,
    concept: str,
    mode: str,
    phone_number: str = "",
    expiration_seconds: int = 600,
    success_url: str = "",
    back_url: str = "",
    client_reference_id: str = "",
) -> dict[str, Any]:
    num_ref = _gen_num_ref()
    safe_concept = _clean_concept(concept)
    amount_mxn = round(amount_cents / 100.0, 2)
    expires_at = int(time.time()) + expiration_seconds

    if os.environ.get("PEY_MODE", "mock") != "live":
        tag = f"{int(time.time() * 1000)}{random.randint(100, 999)}"
        if mode == "payment_link":
            return {
                "paymentLinkId": f"pl_mock_{tag}",
                "paymentLinkUrl": f"https://app.pey.mx/payment-link/mock-{tag}",
                "numRef": num_ref,
                "expiresAt": expires_at,
                "simulated": True,
            }
        return {
            "codiQrId": f"qr_mock_{tag}",
            "qrString": f"CODI|PEY_WP|{bank_account_id}|{amount_mxn:.2f}|{num_ref}|{concept[:25]}",
            "numRef": num_ref,
            "expiresAt": expires_at,
            "mode": mode,
            "phoneNumber": phone_number,
            "simulated": True,
        }

    base = os.environ.get("PEY_API_BASE_URL", "https://api.pey.mx").rstrip("/")
    if mode == "payment_link":
        pl_body: dict[str, Any] = {
            "amount": amount_mxn,
            "successUrl": success_url or "https://app.pey.mx/payment-link/success",
            "backUrl": back_url or "https://app.pey.mx/payment-link/cancel",
        }
        if client_reference_id:
            pl_body["clientReferenceId"] = client_reference_id[:255]
        res = _http_json("POST", f"{base}/payment-link/create", api_key, pl_body)
        return {
            "paymentLinkId": res.get("id") or res.get("paymentLinkId", ""),
            "paymentLinkUrl": res.get("url") or res.get("paymentLinkUrl", ""),
            "numRef": num_ref,
            "expiresAt": expires_at,
            "simulated": False,
        }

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
        return {"status": "PENDING", "simulated": True}
    base = os.environ.get("PEY_API_BASE_URL", "https://api.pey.mx").rstrip("/")
    return _http_json("GET", f"{base}/transaction/codi/qr/{codi_qr_id}", api_key)
