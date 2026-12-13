"""Sesiones opacas, PIN con scrypt y control de acceso por rol.

El token se entrega una vez; en DynamoDB solo se guarda su SHA-256.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass

from . import db, ids, secrets_store
from .http import ApiError, bearer_token

SESSION_TTL = 12 * 3600
WS_TICKET_TTL = 60
PAIR_TTL = 120

ROLES = ("OWNER", "CASHIER", "AUDITOR")

# Permisos por rol. Todo lo que no está aquí se niega.
PERMISSIONS = {
    "OWNER": {"sales:write", "sales:read", "sales:deliver", "cash:write", "ledger:read", "bank:write", "bank:read",
              "credentials:write", "channels:write", "channels:read", "pair:start", "demo:simulate", "ws"},
    "CASHIER": {"sales:write", "sales:read", "sales:deliver", "cash:write", "ledger:read", "bank:read", "demo:simulate", "ws"},
    "AUDITOR": {"sales:read", "ledger:read", "bank:read", "channels:read", "ws"},
}


@dataclass(frozen=True)
class Principal:
    user_id: str
    account_id: str
    role: str

    def require(self, permission: str) -> None:
        if permission not in PERMISSIONS.get(self.role, set()):
            raise ApiError(403, "FORBIDDEN", permission)

    def same_account(self, account_id: str | None) -> str:
        """Aísla tenants: el cliente nunca elige otra cuenta distinta a la de su sesión."""
        if account_id and account_id != self.account_id:
            raise ApiError(403, "FORBIDDEN", "account")
        return self.account_id


def _sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _pepper() -> bytes:
    return secrets_store.get_or_create(secrets_store.path("app", "login-pepper"), lambda: secrets.token_hex(32)).encode()


def hash_pin(pin: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(pin.encode() + _pepper(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${digest.hex()}"


def check_pin(pin: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    return hmac.compare_digest(hash_pin(pin, bytes.fromhex(salt_hex)).split("$")[2], digest_hex)


def issue_session(user_id: str, account_id: str, role: str) -> tuple[str, int]:
    token = "tqs_" + secrets.token_urlsafe(32)
    expires = ids.now_ts() + SESSION_TTL
    db.table().put_item(Item={
        "PK": f"SESSION#{_sha(token)}", "SK": "SESSION", "userId": user_id, "accountId": account_id,
        "role": role, "expiresAt": expires, "ttl": expires,
    })
    return token, expires


def revoke_session(token: str) -> None:
    db.table().delete_item(Key={"PK": f"SESSION#{_sha(token)}", "SK": "SESSION"})


def principal_from_token(token: str | None) -> Principal:
    if not token:
        raise ApiError(401, "UNAUTHORIZED")
    item = db.get(f"SESSION#{_sha(token)}", "SESSION")
    if not item or int(item["expiresAt"]) < ids.now_ts():
        raise ApiError(401, "UNAUTHORIZED")
    member = db.get(db.acc_pk(item["accountId"]), f"MEMBER#{item['userId']}")
    if not member or member.get("status", "ACTIVE") != "ACTIVE" or member["role"] != item["role"]:
        raise ApiError(401, "UNAUTHORIZED")
    return Principal(item["userId"], item["accountId"], item["role"])


def principal(event: dict) -> Principal:
    return principal_from_token(bearer_token(event))


def issue_ws_ticket(p: Principal) -> tuple[str, int]:
    ticket = "tqw_" + secrets.token_urlsafe(24)
    expires = ids.now_ts() + WS_TICKET_TTL
    db.table().put_item(Item={
        "PK": f"WSTICKET#{_sha(ticket)}", "SK": "TICKET", "userId": p.user_id, "accountId": p.account_id,
        "role": p.role, "expiresAt": expires, "ttl": expires,
    })
    return ticket, expires


def consume_ws_ticket(ticket: str | None) -> Principal:
    """Un solo uso: se borra con condición para que dos conexiones no usen el mismo ticket."""
    if not ticket:
        raise ApiError(401, "UNAUTHORIZED")
    try:
        old = db.table().delete_item(
            Key={"PK": f"WSTICKET#{_sha(ticket)}", "SK": "TICKET"},
            ConditionExpression="attribute_exists(PK)",
            ReturnValues="ALL_OLD",
        ).get("Attributes")
    except db.client().exceptions.ConditionalCheckFailedException:
        raise ApiError(401, "UNAUTHORIZED") from None
    if not old or int(old["expiresAt"]) < ids.now_ts():
        raise ApiError(401, "UNAUTHORIZED")
    return Principal(old["userId"], old["accountId"], old["role"])


def new_pair_code() -> str:
    alphabet = "ABCDEFGHJKMNPQRSTVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(8))
