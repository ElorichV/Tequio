"""Conciliación por polling: pey no manda webhook de vencimientos ni rechazos y los webhooks pueden perderse."""
from __future__ import annotations

import logging

from boto3.dynamodb.conditions import Key

from . import config, db, ids, pey, sales

log = logging.getLogger(__name__)

GRACE_SECONDS = 120


def run_once(limit: int = 50) -> dict:
    now = ids.now_ts()
    # Ventas pendientes ordenadas por vencimiento; se revisan las que vencen pronto o ya vencieron.
    items = db.table().query(
        IndexName="GSI2",
        KeyConditionExpression=Key("GSI2PK").eq("PENDING_SALE") & Key("GSI2SK").lt(f"{now + 3600:012d}"),
        Limit=limit,
    ).get("Items", [])
    out = {"checked": 0, "paid": 0, "expired": 0, "errors": 0}
    for item in items:
        out["checked"] += 1
        account_id = item["accountId"]
        if config.pey_mode() == "live" and item.get("codiQrId"):
            try:
                txs = pey.client_for(account_id).qr_transactions(item["codiQrId"])
            except pey.PeyError:
                out["errors"] += 1
                continue
            for tx in txs:
                if tx.get("status") != "PAID" or not tx.get("id"):
                    continue
                result = sales.apply_payment(
                    account_id, sale=item, transaction_id=tx["id"], amount_cents=pey.mxn_to_cents(tx.get("amount", 0)),
                    tracking_key=(tx.get("metadata") or {}).get("trackingKey"),
                    paid_at=ids.iso(int(tx["datePaid"]) / (1000 if int(tx["datePaid"]) > 10**11 else 1)) if tx.get("datePaid") else None,
                    source="reconcile", simulated=False,
                )
                if result in ("PAID", "PAID_LATE"):
                    out["paid"] += 1
        fresh = sales.get_sale(account_id, item["saleId"])
        if fresh and fresh["status"] == "PENDING" and int(fresh["expiresAt"]) + GRACE_SECONDS < now:
            if sales.expire_sale(fresh):
                out["expired"] += 1
    return out
