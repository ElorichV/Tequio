"""Procesa webhooks de pey: firma sobre el cuerpo crudo, dedupe WH#, despacho por tipo."""
from __future__ import annotations

import json
import logging

from . import db, events, ids, pey, sales, stdwh
from .http import ApiError

log = logging.getLogger(__name__)

WH_TTL = 7 * 24 * 3600
PAYMENT_TYPES = {"codi.qr.payment_received", "codi.pn.payment_received"}


def process(account_id: str, raw: bytes, headers: dict, secret: str | None, *, simulated: bool = False) -> dict:
    if not secret:
        raise ApiError(412, "WEBHOOK_SECRET_MISSING")
    try:
        webhook_id = stdwh.verify(secret, raw, headers)
    except stdwh.WebhookVerificationError:
        raise ApiError(401, "INVALID_SIGNATURE") from None
    try:
        payload = json.loads(raw)
    except ValueError:
        raise ApiError(400, "INVALID_JSON") from None
    if not isinstance(payload, dict):
        raise ApiError(400, "INVALID_JSON")

    now = ids.now_ts()
    if not db.put_new({"PK": f"WH#{account_id}#{webhook_id}", "SK": "WH", "type": payload.get("type"),
                       "receivedAt": ids.iso(now), "ttl": now + WH_TTL}):
        return {"ok": True, "duplicate": True, "reason": "WEBHOOK_ID"}

    try:
        return _dispatch(account_id, payload, simulated)
    except Exception:
        # Libera el WH# para que el reintento de pey se procese.
        db.table().delete_item(Key={"PK": f"WH#{account_id}#{webhook_id}", "SK": "WH"})
        raise


def _dispatch(account_id: str, payload: dict, simulated: bool) -> dict:
    kind = payload.get("type")
    if kind in PAYMENT_TYPES:
        sale = sales.find_sale_for_payment(account_id, payload)
        if not sale:
            log.warning("payment for unknown sale account=%s", account_id)
            return {"ok": True, "ignored": "UNKNOWN_SALE"}
        try:
            amount_cents = pey.mxn_to_cents(payload.get("amount"))
        except Exception:  # noqa: BLE001
            raise ApiError(400, "INVALID_AMOUNT") from None
        result = sales.apply_payment(
            account_id, sale=sale, transaction_id=str(payload.get("transactionId") or ""), amount_cents=amount_cents,
            tracking_key=(payload.get("metadata") or {}).get("trackingKey"), paid_at=payload.get("datePaid"),
            source="webhook", simulated=simulated or sale.get("mode") == "mock",
        )
        return {"ok": True, "result": result, "saleId": sale["saleId"]}
    if kind == "bank.account.updated":
        bank_id = payload.get("bankAccountId") or payload.get("id")
        status = payload.get("codiStatus")
        if bank_id and status in ("PENDING", "PROCESSING", "ACTIVE", "ERROR"):
            try:
                db.table().update_item(
                    Key={"PK": db.acc_pk(account_id), "SK": f"BANK#{bank_id}"},
                    UpdateExpression="SET codiStatus = :s, updatedAt = :t", ConditionExpression="attribute_exists(PK)",
                    ExpressionAttributeValues={":s": status, ":t": ids.iso()},
                )
            except db.client().exceptions.ConditionalCheckFailedException:
                return {"ok": True, "ignored": "UNKNOWN_BANK_ACCOUNT"}
            item = db.get(db.acc_pk(account_id), f"BANK#{bank_id}")
            from .bank import to_public as bank_public

            events.publish(account_id, "bank_account.updated", bank_public(item))
        return {"ok": True, "result": "BANK_UPDATED"}
    return {"ok": True, "ignored": kind or "UNKNOWN_TYPE"}
