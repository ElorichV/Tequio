"""CLABEs del comercio. Solo se guardan los últimos 4 dígitos; la CLABE completa va directo a pey."""
from __future__ import annotations

import re

from . import db, events, ids, pey, secrets_store
from .auth import Principal
from .http import ApiError

CLABE_RE = re.compile(r"^[0-9]{18}$")
_WEIGHTS = (3, 7, 1)

# Catalogo de bancos en Mexico por prefijo ABM/Banxico (primeros 3 digitos de CLABE)
BANKS_BY_PREFIX = {
    "002": "Banamex",
    "012": "BBVA Mexico",
    "014": "Santander",
    "021": "HSBC",
    "030": "Banco del Bajio",
    "032": "IXE",
    "036": "Inbursa",
    "044": "Scotiabank",
    "058": "Banregio",
    "059": "Invex",
    "062": "Afirme",
    "072": "Banorte",
    "127": "Banco Azteca",
    "137": "BanCoppel",
    "166": "Banco del Bienestar",
    "638": "Nu Mexico",
    "646": "STP",
    "722": "Mercado Pago W",
}


def bank_from_clabe(clabe: str) -> tuple[str, str]:
    code = (clabe or "")[:3]
    return code, BANKS_BY_PREFIX.get(code, f"Institucion {code}")


def clabe_is_valid(clabe: str) -> bool:
    if not CLABE_RE.match(clabe or ""):
        return False
    total = sum((int(d) * _WEIGHTS[i % 3]) % 10 for i, d in enumerate(clabe[:17]))
    return (10 - total % 10) % 10 == int(clabe[17])


def to_public(item: dict) -> dict:
    return {
        "bankAccountId": item["bankAccountId"],
        "alias": item.get("alias", ""),
        "clabeLast4": item.get("clabeLast4", ""),
        "bankCode": item.get("bankCode", ""),
        "bankName": item.get("bankName", ""),
        "beneficiaryName": item.get("beneficiaryName", ""),
        "codiStatus": item.get("codiStatus", "PENDING"),
        "isDefault": bool(item.get("isDefault")),
    }


def list_accounts(p: Principal) -> list[dict]:
    p.require("bank:read")
    return [to_public(i) for i in db.query_prefix(db.acc_pk(p.account_id), "BANK#")]


def register(p: Principal, body: dict) -> dict:
    p.require("bank:write")
    clabe = re.sub(r"\s", "", str(body.get("clabe") or ""))
    if not clabe_is_valid(clabe):
        raise ApiError(400, "INVALID_CLABE")
    if body.get("ownershipDeclared") is not True:
        raise ApiError(400, "OWNERSHIP_NOT_DECLARED", "La CLABE debe ser del propio comercio")
    entity = body.get("entity")
    if entity not in ("PERSON", "BUSINESS"):
        raise ApiError(400, "INVALID_ENTITY")
    alias = re.sub(r"\s+", " ", str(body.get("alias") or "")).strip()[:40]
    name = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:120]
    if not alias or not name:
        raise ApiError(400, "MISSING_FIELDS")
    tax_id = str(body.get("taxId") or "").strip().upper()[:13] or None
    try:
        res = pey.client_for(p.account_id).register_bank_account(alias=alias, name=name, clabe=clabe, entity=entity, tax_id=tax_id)
    except pey.PeyError as exc:
        raise ApiError(502 if exc.status >= 500 else 400, "PEY_ERROR", exc.message) from None
    existing = db.query_prefix(db.acc_pk(p.account_id), "BANK#")
    bank_code, bank_name = bank_from_clabe(clabe)
    if body.get("storeClabeEncrypted") is True:
        secrets_store.put(secrets_store.account_path(p.account_id, "bank", res["id"], "clabe"), clabe)
    item = {"PK": db.acc_pk(p.account_id), "SK": f"BANK#{res['id']}", "bankAccountId": res["id"], "alias": alias,
            "clabeLast4": clabe[-4:], "bankCode": bank_code, "bankName": bank_name, "beneficiaryName": name,
            "codiStatus": res.get("codiStatus", "PENDING"), "isDefault": not existing,
            "entity": entity, "createdAt": ids.iso(), "createdBy": p.user_id}
    db.table().put_item(Item=item)
    public = to_public(item)
    events.publish(p.account_id, "bank_account.updated", public)
    return public


def refresh(p: Principal, bank_account_id: str) -> dict:
    p.require("bank:read")
    item = db.get(db.acc_pk(p.account_id), f"BANK#{bank_account_id}")
    if not item:
        raise ApiError(404, "BANK_ACCOUNT_NOT_FOUND")
    try:
        res = pey.client_for(p.account_id).get_bank_account(bank_account_id)
    except pey.PeyError as exc:
        raise ApiError(502, "PEY_ERROR", exc.message) from None
    status = res.get("codiStatus")
    if status in ("PENDING", "PROCESSING", "ACTIVE", "ERROR") and status != item.get("codiStatus"):
        db.table().update_item(Key={"PK": item["PK"], "SK": item["SK"]}, UpdateExpression="SET codiStatus = :s",
                               ExpressionAttributeValues={":s": status})
        item["codiStatus"] = status
        events.publish(p.account_id, "bank_account.updated", to_public(item))
    return to_public(item)
