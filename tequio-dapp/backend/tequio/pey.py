"""Cliente de api.pey.mx (OpenAPI 2026-10-20) y doble para PEY_MODE=mock.

Montos: centavos dentro de Tequio, pesos (number) hacia pey.
"""
from __future__ import annotations

import json
import re
import secrets
import urllib.error
import urllib.request
from decimal import ROUND_HALF_UP, Decimal

from . import config, ids, secrets_store

NUM_REF_RE = re.compile(r"^[0-9]{1,7}$")
_CONCEPT_RE = re.compile(r"[^0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ .,\-]")


class PeyError(Exception):
    def __init__(self, status: int, message: str, request_id: str | None = None):
        super().__init__(message)
        self.status, self.message, self.request_id = status, message, request_id


def cents_to_mxn(cents: int) -> float:
    return float((Decimal(int(cents)) / 100).quantize(Decimal("0.01")))


def mxn_to_cents(amount) -> int:
    return int((Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def clean_concept(concept: str) -> str:
    text = _CONCEPT_RE.sub("", (concept or "").strip())
    text = re.sub(r"\s+", " ", text).strip()
    return (text or "Venta")[:40]


def check_num_ref(num_ref: str) -> str:
    if not NUM_REF_RE.match(num_ref or "") or num_ref.strip("0") == "":
        raise ValueError("numRef must be 1-7 digits and not zero")
    return num_ref


def scalar_metadata(meta: dict) -> dict:
    out = {}
    for k, v in list(meta.items())[:50]:
        if v is None or isinstance(v, (dict, list)):
            continue
        out[str(k)[:40]] = str(v)[:500]
    return out


class LivePey:
    mode = "live"

    def __init__(self, api_key: str, base_url: str | None = None, timeout: float = 8.0):
        if not api_key:
            raise PeyError(412, "PEY_CREDENTIALS_MISSING")
        self._key, self._base, self._timeout = api_key, base_url or config.pey_base_url(), timeout

    def _req(self, method: str, path: str, body: dict | None = None) -> dict:
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self._base + path, data=data, method=method)
        req.add_header("Authorization", f"Bearer {self._key}")
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            message, request_id = f"HTTP {exc.code}", None
            try:
                err = json.loads(exc.read()).get("error") or {}
                message, request_id = err.get("message") or message, err.get("requestId")
            except (ValueError, AttributeError):
                pass
            raise PeyError(exc.code, message, request_id) from None
        except (urllib.error.URLError, TimeoutError) as exc:
            raise PeyError(503, "PEY_UNAVAILABLE") from exc

    def create_qr(self, *, amount_cents: int, concept: str, num_ref: str, expiration: int, bank_account_id: str | None, metadata: dict) -> dict:
        body = {
            "amount": cents_to_mxn(amount_cents),
            "concept": clean_concept(concept),
            "numRef": check_num_ref(num_ref),
            "expiration": expiration,
            "generateImage": True,
            "metadata": scalar_metadata(metadata),
        }
        if bank_account_id:
            body["bankAccountId"] = bank_account_id
        return self._req("POST", "/codi/qr", body)

    def create_pn(self, *, amount_cents: int, phone_number: str, concept: str, num_ref: str, expiration: int, bank_account_id: str | None, metadata: dict) -> dict:
        body = {
            "amount": cents_to_mxn(amount_cents),
            "phoneNumber": phone_number,
            "concept": clean_concept(concept),
            "numRef": check_num_ref(num_ref),
            "expiration": expiration,
            "metadata": scalar_metadata(metadata),
        }
        if bank_account_id:
            body["bankAccountId"] = bank_account_id
        return self._req("POST", "/codi/pn", body)

    def qr_transactions(self, codi_qr_id: str) -> list[dict]:
        items, token = [], None
        for _ in range(10):
            suffix = f"?nextToken={urllib.request.quote(token)}" if token else ""
            page = self._req("GET", f"/transaction/codi/qr/{urllib.request.quote(codi_qr_id)}{suffix}")
            items.extend(page.get("items") or [])
            token = page.get("nextToken")
            if not token:
                break
        return items

    def get_transaction(self, transaction_id: str) -> dict:
        return self._req("GET", f"/transaction/{urllib.request.quote(transaction_id)}")

    def register_bank_account(self, *, alias: str, name: str, clabe: str, entity: str, tax_id: str | None) -> dict:
        body = {"alias": alias, "name": name, "clabe": clabe, "entity": entity}
        if tax_id:
            body["taxId"] = tax_id
        return self._req("POST", "/bank-account", body)

    def get_bank_account(self, bank_account_id: str) -> dict:
        return self._req("GET", f"/bank-account/{urllib.request.quote(bank_account_id)}")


class MockPey:
    """Doble de pey. No toca la red. Los pagos se generan con /api/demo/simulate-payment."""

    mode = "mock"

    def create_qr(self, *, amount_cents: int, concept: str, num_ref: str, expiration: int, bank_account_id: str | None, metadata: dict) -> dict:
        check_num_ref(num_ref)
        qr_id = "mockqr_" + secrets.token_hex(8)
        return {"id": qr_id, "qrString": f"SIMULADO|{qr_id}|{cents_to_mxn(amount_cents)}|{num_ref}", "qrImage": None}

    def create_pn(self, *, amount_cents: int, phone_number: str, concept: str, num_ref: str, expiration: int, bank_account_id: str | None, metadata: dict) -> dict:
        check_num_ref(num_ref)
        return {"transactionId": "mocktx_" + secrets.token_hex(8), "codiId": "mockpn_" + secrets.token_hex(6)}

    def qr_transactions(self, codi_qr_id: str) -> list[dict]:
        return []

    def get_transaction(self, transaction_id: str) -> dict:
        return {"id": transaction_id, "status": "PENDING"}

    def register_bank_account(self, *, alias: str, name: str, clabe: str, entity: str, tax_id: str | None) -> dict:
        return {"id": "mockbank_" + secrets.token_hex(6), "codiStatus": "PENDING"}

    def get_bank_account(self, bank_account_id: str) -> dict:
        return {"id": bank_account_id, "codiStatus": "ACTIVE"}


def client_for(account_id: str):
    if config.pey_mode() == "mock":
        return MockPey()
    key = secrets_store.get(secrets_store.account_path(account_id, "pey", "api-key"))
    return LivePey(key or "")


def webhook_secret_for(account_id: str) -> str | None:
    """Secreto con el que se verifican los webhooks de pey de esta cuenta.

    En mock se genera uno por cuenta: el simulador firma con él y el webhook lo verifica con
    exactamente el mismo código que en live.
    """
    name = secrets_store.account_path(account_id, "pey", "webhook-secret")
    if config.pey_mode() == "mock":
        from . import stdwh

        return secrets_store.get_or_create(name, stdwh.new_secret)
    return secrets_store.get(name)


def simulation_secret_for(account_id: str) -> str:
    """Secreto separado para simulaciones en live. Nunca es el secreto real de pey."""
    from . import stdwh

    return secrets_store.get_or_create(secrets_store.account_path(account_id, "sim", "webhook-secret"), stdwh.new_secret)


def payment_payload(*, sale: dict, transaction_id: str, amount_cents: int, simulated: bool) -> dict:
    """Payload con la forma documentada de codi.qr.payment_received / codi.pn.payment_received."""
    is_qr = sale.get("method") == "CODI_QR"
    payload = {
        "type": "codi.qr.payment_received" if is_qr else "codi.pn.payment_received",
        "transactionId": transaction_id,
        "amount": cents_to_mxn(amount_cents),
        "bankAccountId": sale.get("bankAccountId"),
        "concept": sale.get("concept"),
        "numRef": sale.get("numRef"),
        "datePaid": ids.iso_ms(),
        "metadata": {
            "trackingKey": ("SIM" if simulated else "") + secrets.token_hex(6).upper(),
            "externalMetadata": {"saleId": sale["saleId"], "accountId": sale["accountId"], "channel": "POS"},
        },
    }
    if is_qr:
        payload["codiQrId"] = sale.get("codiQrId")
    else:
        payload["codiId"] = sale.get("codiPnId")
    return payload
