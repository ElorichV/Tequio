"""Cuentas, usuarios, inicio de sesión y vinculación de dispositivos."""
from __future__ import annotations

import re

from . import auth, config, db, ids, sales
from .auth import Principal
from .http import ApiError

HANDLE_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")
PIN_RE = re.compile(r"^[0-9]{6,12}$")
ACCOUNT_RE = re.compile(r"^[a-z0-9-]{3,40}$")
MAX_LOGIN_FAILS = 5


def _profile_public(item: dict) -> dict:
    policy = item.get("demoPolicy")
    return {"accountId": item["accountId"], "displayName": item.get("displayName", ""),
            "businessKeyword": item.get("businessKeyword", ""), "entityType": item.get("entityType", "PERSON"),
            "accountMode": item.get("accountMode", "MERCHANT"),
            "demoPolicy": {"maxAmountCents": int(policy["maxAmountCents"])} if policy else None,
            "showPublicStats": bool(item.get("showPublicStats"))}


def create_account(body: dict, *, account_id: str | None = None, demo_max_cents: int | None = None,
                   show_public_stats: bool = False) -> dict:
    handle = str(body.get("loginHandle") or "").strip().lower()
    pin = str(body.get("pin") or "")
    if not HANDLE_RE.match(handle):
        raise ApiError(400, "INVALID_LOGIN_HANDLE")
    if not PIN_RE.match(pin):
        raise ApiError(400, "INVALID_PIN", "6 a 12 dígitos")
    display = re.sub(r"\s+", " ", str(body.get("displayName") or "")).strip()[:60]
    keyword = re.sub(r"\s+", " ", str(body.get("businessKeyword") or "")).strip()[:24]
    entity = body.get("entityType", "PERSON")
    account_mode = str(body.get("accountMode") or "MERCHANT").upper()
    if account_mode not in ("MERCHANT", "CUSTOMER"):
        raise ApiError(400, "INVALID_ACCOUNT_MODE", "accountMode debe ser MERCHANT o CUSTOMER")
    if not display or entity not in ("PERSON", "BUSINESS"):
        raise ApiError(400, "MISSING_FIELDS")
    account_id = account_id or ("acc-" + ids.ulid().lower())
    if not ACCOUNT_RE.match(account_id):
        raise ApiError(400, "INVALID_ACCOUNT_ID")
    user_id = "usr-" + ids.ulid().lower()
    now = ids.iso()
    profile = {"PK": db.acc_pk(account_id), "SK": "PROFILE", "accountId": account_id, "displayName": display,
               "businessKeyword": keyword, "entityType": entity, "accountMode": account_mode, "createdAt": now,
               "showPublicStats": show_public_stats,
               "merchantIdHash": sales.merchant_id_hash(account_id), "onchainReceipts": 0, "onchainDeliveries": 0}
    if demo_max_cents is not None:
        profile["demoPolicy"] = {"maxAmountCents": demo_max_cents}
    tn = config.table_name()
    try:
        db.client().transact_write_items(TransactItems=[
            {"Put": {"TableName": tn, "Item": {"PK": f"LOGIN#{handle}", "SK": "USER", "userId": user_id},
                     "ConditionExpression": "attribute_not_exists(PK)"}},
            {"Put": {"TableName": tn, "Item": profile, "ConditionExpression": "attribute_not_exists(PK)"}},
            {"Put": {"TableName": tn, "Item": {"PK": f"USER#{user_id}", "SK": "PROFILE", "userId": user_id,
                                                "loginHandle": handle, "pinHash": auth.hash_pin(pin), "createdAt": now}}},
            {"Put": {"TableName": tn, "Item": {"PK": db.acc_pk(account_id), "SK": f"MEMBER#{user_id}", "userId": user_id,
                                                "role": "OWNER", "status": "ACTIVE", "GSI1PK": f"USER#{user_id}",
                                                "GSI1SK": db.acc_pk(account_id), "createdAt": now}}},
            {"Put": {"TableName": tn, "Item": {"PK": db.acc_pk(account_id), "SK": "CHANNEL#pos", "channelId": "pos",
                                                "type": "POS", "displayName": "Mostrador", "source": "tequio://pos",
                                                "status": "ACTIVE", "createdAt": now}}},
        ])
    except db.client().exceptions.TransactionCanceledException:
        raise ApiError(409, "ALREADY_EXISTS") from None
    token, _ = auth.issue_session(user_id, account_id, "OWNER")
    return {"accountId": account_id, "userId": user_id, "sessionToken": token, "role": "OWNER", "accountMode": account_mode}


def login(body: dict) -> dict:
    handle = str(body.get("loginHandle") or "").strip().lower()
    pin = str(body.get("pin") or "")
    ref = db.get(f"LOGIN#{handle}", "USER") if HANDLE_RE.match(handle) else None
    user = db.get(f"USER#{ref['userId']}", "PROFILE") if ref else None
    if user and int(user.get("failedLogins", 0)) >= MAX_LOGIN_FAILS and int(user.get("lockedUntil", 0)) > ids.now_ts():
        raise ApiError(423, "LOCKED")
    if not user or not auth.check_pin(pin, user["pinHash"]):
        if user:
            fails = int(user.get("failedLogins", 0)) + 1
            db.table().update_item(Key={"PK": user["PK"], "SK": "PROFILE"},
                                   UpdateExpression="SET failedLogins = :f, lockedUntil = :l",
                                   ExpressionAttributeValues={":f": fails, ":l": ids.now_ts() + 900 if fails >= MAX_LOGIN_FAILS else 0})
        raise ApiError(401, "INVALID_CREDENTIALS")
    db.table().update_item(Key={"PK": user["PK"], "SK": "PROFILE"}, UpdateExpression="SET failedLogins = :z",
                           ExpressionAttributeValues={":z": 0})
    memberships = db.query_index("GSI1", "GSI1PK", f"USER#{user['userId']}")
    active = [m for m in memberships if m.get("status", "ACTIVE") == "ACTIVE"]
    if not active:
        raise ApiError(403, "NO_ACCOUNT")
    first = active[0]
    account_id = first["PK"].split("#", 1)[1]
    token, expires = auth.issue_session(user["userId"], account_id, first["role"])
    return {"sessionToken": token, "expiresAt": expires,
            "accounts": [{"accountId": m["PK"].split("#", 1)[1], "role": m["role"]} for m in active]}


def me(p: Principal) -> dict:
    prof = db.get(db.acc_pk(p.account_id), "PROFILE")
    return {"userId": p.user_id, "accountId": p.account_id, "role": p.role, "account": _profile_public(prof)}


def pair_start(p: Principal, body: dict) -> dict:
    p.require("pair:start")
    role = body.get("role", "CASHIER")
    if role not in ("CASHIER", "AUDITOR"):
        raise ApiError(400, "INVALID_ROLE")
    code = auth.new_pair_code()
    expires = ids.now_ts() + auth.PAIR_TTL
    db.table().put_item(Item={"PK": f"PAIR#{code}", "SK": "PAIR", "accountId": p.account_id, "role": role,
                              "createdBy": p.user_id, "expiresAt": expires, "ttl": expires})
    return {"pairCode": code, "expiresAt": expires}


def pair_complete(body: dict) -> dict:
    code = str(body.get("pairCode") or "").strip().upper()
    if not re.match(r"^[A-Z0-9]{8}$", code):
        raise ApiError(400, "INVALID_PAIR_CODE")
    try:
        item = db.table().delete_item(Key={"PK": f"PAIR#{code}", "SK": "PAIR"}, ConditionExpression="attribute_exists(PK)",
                                      ReturnValues="ALL_OLD").get("Attributes")
    except db.client().exceptions.ConditionalCheckFailedException:
        raise ApiError(404, "PAIR_CODE_NOT_FOUND") from None
    if int(item["expiresAt"]) < ids.now_ts():
        raise ApiError(410, "PAIR_CODE_EXPIRED")
    user_id = "dev-" + ids.ulid().lower()
    name = re.sub(r"\s+", " ", str(body.get("deviceName") or "Dispositivo")).strip()[:40]
    db.table().put_item(Item={"PK": db.acc_pk(item["accountId"]), "SK": f"MEMBER#{user_id}", "userId": user_id,
                              "role": item["role"], "status": "ACTIVE", "deviceName": name, "GSI1PK": f"USER#{user_id}",
                              "GSI1SK": db.acc_pk(item["accountId"]), "createdAt": ids.iso(), "invitedBy": item["createdBy"]})
    token, _ = auth.issue_session(user_id, item["accountId"], item["role"])
    return {"sessionToken": token, "accountId": item["accountId"], "role": item["role"]}


def public_stats(account_id: str | None) -> dict:
    account_id = account_id or config.demo_account_id()
    prof = db.get(db.acc_pk(account_id), "PROFILE") if ACCOUNT_RE.match(account_id or "") else None
    if not prof:
        raise ApiError(404, "ACCOUNT_NOT_FOUND")
    show = bool(prof.get("showPublicStats"))
    return {"merchantId": account_id, "displayName": prof.get("displayName", ""), "chainId": 84532,
            "registryAddress": config.registry_address() or None,
            "onchainReceipts": int(prof.get("onchainReceipts", 0)) if show else None,
            "onchainDeliveries": int(prof.get("onchainDeliveries", 0)) if show else None,
            "mode": config.pey_mode()}
