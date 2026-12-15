"""Modo Cliente: perfiles de transferencia (CLABE segura) y verificacion de recibos."""
from __future__ import annotations

import re

from . import bank, db, ids, secrets_store
from .auth import Principal
from .http import ApiError

_PURPOSES = ("REFUND", "FAVORITE_MERCHANT", "PERSONAL")


def _to_public(item: dict) -> dict:
    return {
        "profileId": item["profileId"],
        "alias": item.get("alias", ""),
        "beneficiaryName": item.get("beneficiaryName", ""),
        "clabeLast4": item.get("clabeLast4", ""),
        "bankCode": item.get("bankCode", ""),
        "bankName": item.get("bankName", ""),
        "purpose": item.get("purpose", "PERSONAL"),
        "createdAt": item.get("createdAt", ""),
    }


def list_transfer_profiles(p: Principal) -> list[dict]:
    items = db.query_prefix(f"USER#{p.user_id}", "TPROFILE#")
    return [_to_public(i) for i in items]


def create_transfer_profile(p: Principal, body: dict) -> dict:
    clabe = re.sub(r"\s", "", str(body.get("clabe") or ""))
    if not bank.clabe_is_valid(clabe):
        raise ApiError(400, "INVALID_CLABE", "CLABE invalida (18 digitos y digito verificador 3-7-1)")
    alias = re.sub(r"\s+", " ", str(body.get("alias") or "")).strip()[:40]
    beneficiary = re.sub(r"\s+", " ", str(body.get("beneficiaryName") or "")).strip()[:120]
    purpose = str(body.get("purpose") or "PERSONAL").upper()
    if purpose not in _PURPOSES:
        raise ApiError(400, "INVALID_PURPOSE", "purpose debe ser REFUND, FAVORITE_MERCHANT o PERSONAL")
    if not alias or not beneficiary:
        raise ApiError(400, "MISSING_FIELDS", "alias y beneficiaryName son obligatorios")

    profile_id = "tp_" + ids.ulid().lower()[-12:]
    bank_code, bank_name = bank.bank_from_clabe(clabe)

    # La CLABE completa nunca se guarda en texto plano en DynamoDB: va cifrada a SSM SecureString.
    secrets_store.put(secrets_store.path("users", p.user_id, "tprofiles", profile_id, "clabe"), clabe)

    item = {
        "PK": f"USER#{p.user_id}",
        "SK": f"TPROFILE#{profile_id}",
        "profileId": profile_id,
        "userId": p.user_id,
        "alias": alias,
        "beneficiaryName": beneficiary,
        "clabeLast4": clabe[-4:],
        "bankCode": bank_code,
        "bankName": bank_name,
        "purpose": purpose,
        "createdAt": ids.iso(),
    }
    db.table().put_item(Item=item)
    return _to_public(item)


def delete_transfer_profile(p: Principal, profile_id: str) -> dict:
    key = {"PK": f"USER#{p.user_id}", "SK": f"TPROFILE#{profile_id}"}
    if not db.get(key["PK"], key["SK"]):
        raise ApiError(404, "TRANSFER_PROFILE_NOT_FOUND")
    db.table().delete_item(Key=key)
    secrets_store.delete(secrets_store.path("users", p.user_id, "tprofiles", profile_id, "clabe"))
    return {"deleted": True, "profileId": profile_id}


def verify_receipt(sale_id: str, merchant_id: str | None = None, p: Principal | None = None) -> dict:
    """Consulta verificable de recibo para el cliente sin exponer CLABEs ni datos del comercio."""
    target_account = merchant_id or (p.account_id if p else None)
    if not target_account:
        raise ApiError(400, "MISSING_MERCHANT_ID")
    sale = db.get(db.acc_pk(target_account), f"SALE#{sale_id}")
    if not sale:
        raise ApiError(404, "SALE_NOT_FOUND")
    return {
        "saleId": sale["saleId"],
        "status": sale["status"],
        "amountCents": int(sale["amountCents"]),
        "numRef": sale.get("numRef", ""),
        "channel": sale.get("channel", "POS"),
        "paidAt": sale.get("paidAt"),
        "deliveredAt": sale.get("deliveredAt"),
        "onchain": sale.get("onchain") or {"status": "NONE"},
    }
