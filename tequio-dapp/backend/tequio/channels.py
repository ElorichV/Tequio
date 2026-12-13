"""Canales externos (WordPress, Shopify) y su ingesta por CloudEvents firmados con Standard Webhooks.

Los bounties no importan este código: solo hablan el contrato abierto de 07 §3.3.
"""
from __future__ import annotations

import json
import re

from . import config, db, events, ids, secrets_store, stdwh
from .auth import Principal
from .http import ApiError
from .sales import _counter_update, _int, empty_onchain, ledger_adds, to_public

SOURCE_RE = {"WORDPRESS": re.compile(r"^wordpress://[a-z0-9.-]{3,253}$"), "SHOPIFY": re.compile(r"^shopify://[a-z0-9-]+\.myshopify\.com$")}
EVENT_TYPES = {"com.tequio.channel.payment.confirmed", "com.tequio.channel.payment.overpayment_detected",
               "com.tequio.channel.order.refunded_manually"}
REF_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


def _public(item: dict) -> dict:
    return {"channelId": item["channelId"], "type": item["type"], "displayName": item.get("displayName", ""),
            "source": item.get("source", ""), "status": item.get("status", "ACTIVE"), "lastEventAt": item.get("lastEventAt")}


def list_channels(p: Principal) -> list[dict]:
    p.require("channels:read")
    return [_public(i) for i in db.query_prefix(db.acc_pk(p.account_id), "CHANNEL#")]


def create_channel(p: Principal, body: dict) -> dict:
    p.require("channels:write")
    kind = body.get("type")
    source = str(body.get("source") or "").strip().lower()
    if kind not in SOURCE_RE or not SOURCE_RE[kind].match(source):
        raise ApiError(400, "INVALID_CHANNEL")
    display = re.sub(r"\s+", " ", str(body.get("displayName") or "")).strip()[:60] or kind.title()
    channel_id = ("wp-" if kind == "WORDPRESS" else "sh-") + ids.ulid().lower()[-12:]
    secret = stdwh.new_secret()
    secrets_store.put(secrets_store.account_path(p.account_id, "channels", channel_id, "ingest-secret"), secret)
    item = {"PK": db.acc_pk(p.account_id), "SK": f"CHANNEL#{channel_id}", "channelId": channel_id, "type": kind,
            "displayName": display, "source": source, "status": "ACTIVE", "createdAt": ids.iso()}
    db.client().transact_write_items(TransactItems=[
        {"Put": {"TableName": config.table_name(), "Item": item}},
        {"Put": {"TableName": config.table_name(), "Item": {"PK": f"CHANNELID#{channel_id}", "SK": "CHANNEL",
                                                             "accountId": p.account_id},
                 "ConditionExpression": "attribute_not_exists(PK)"}},
    ])
    public = _public(item)
    events.publish(p.account_id, "channel.connected", public)
    return {**public, "ingestUrl": f"{config.public_base_url()}/api/channels/ingest/{channel_id}", "ingestSecret": secret}


def ingest(channel_id: str, raw: bytes, headers: dict) -> dict:
    if not re.match(r"^(wp|sh)-[0-9a-z]{12}$", channel_id):
        raise ApiError(404, "CHANNEL_NOT_FOUND")
    ref = db.get(f"CHANNELID#{channel_id}", "CHANNEL")
    if not ref:
        raise ApiError(404, "CHANNEL_NOT_FOUND")
    account_id = ref["accountId"]
    channel = db.get(db.acc_pk(account_id), f"CHANNEL#{channel_id}")
    if not channel or channel.get("status") != "ACTIVE":
        raise ApiError(404, "CHANNEL_NOT_FOUND")
    secret = secrets_store.get(secrets_store.account_path(account_id, "channels", channel_id, "ingest-secret"))
    if not secret:
        raise ApiError(412, "CHANNEL_SECRET_MISSING")
    try:
        webhook_id = stdwh.verify(secret, raw, headers)
    except stdwh.WebhookVerificationError:
        raise ApiError(401, "INVALID_SIGNATURE") from None
    try:
        ce = json.loads(raw)
    except ValueError:
        raise ApiError(400, "INVALID_JSON") from None
    if not isinstance(ce, dict) or ce.get("specversion") != "1.0" or ce.get("type") not in EVENT_TYPES:
        raise ApiError(400, "INVALID_CLOUDEVENT")
    if ce.get("source") != channel["source"]:
        raise ApiError(403, "SOURCE_MISMATCH")
    data = ce.get("data") or {}
    if data.get("channel") != channel["type"] or data.get("currency", "MXN") != "MXN":
        raise ApiError(400, "INVALID_CHANNEL_DATA")
    amount = data.get("amountCents")
    tx_id = str(data.get("peyTransactionId") or "")
    order_ref = str(data.get("externalOrderRef") or "")
    if not isinstance(amount, int) or isinstance(amount, bool) or amount < 1 or not tx_id or not REF_RE.match(order_ref):
        raise ApiError(400, "INVALID_CHANNEL_DATA")

    now = ids.now_ts()
    if not db.put_new({"PK": f"WH#{account_id}#{webhook_id}", "SK": "WH", "type": ce["type"], "receivedAt": ids.iso(now),
                       "ttl": now + 7 * 24 * 3600}):
        return {"ok": True, "duplicate": True, "reason": "WEBHOOK_ID"}
    if ce["type"] == "com.tequio.channel.order.refunded_manually":
        return {"ok": True, "result": "NOTED"}

    sale_id = ids.ulid()
    created = ids.iso(now)
    is_over = ce["type"].endswith("overpayment_detected") or bool(data.get("isOverpayment"))
    kind = channel["type"]
    day_adds, month_adds = ledger_adds(kind, amount, True)
    sale_item = {
        "PK": db.acc_pk(account_id), "SK": f"SALE#{sale_id}", "saleId": sale_id, "accountId": account_id, "channel": kind,
        "channelId": channel_id, "status": "PAID", "method": "CODI_QR", "amountCents": amount,
        "concept": f"Pedido {kind.title()}", "numRef": "", "codiQrId": data.get("codiQrId"), "expiresAt": now,
        "requireOtp": False, "mode": config.pey_mode(), "simulated": False, "createdAt": created,
        "peyTransactionId": tx_id, "paidAt": data.get("paidAt") or created, "externalOrderRef": order_ref,
        "overpaymentCount": 1 if is_over else 0, "onchain": dict(empty_onchain(), status="PENDING_RELAY"),
        "GSI1PK": f"LEDGER#{account_id}#{ids.local_date(now)}", "GSI1SK": f"{created}#{sale_id}",
    }
    tn = config.table_name()
    items = [
        {"Put": {"TableName": tn, "Item": {"PK": f"TX#{tx_id}", "SK": "TX", "accountId": account_id, "saleId": sale_id,
                                            "amountCents": amount, "result": "CHANNEL", "source": channel_id, "at": created},
                 "ConditionExpression": "attribute_not_exists(PK)"}},
        {"Put": {"TableName": tn, "Item": sale_item}},
        _counter_update(account_id, f"DAY#{ids.local_date(now)}", day_adds),
        _counter_update(account_id, f"MONTH#{ids.local_date(now)[:7]}", month_adds),
        {"Update": {"TableName": tn, "Key": {"PK": db.acc_pk(account_id), "SK": f"CHANNEL#{channel_id}"},
                    "UpdateExpression": "SET lastEventAt = :t", "ExpressionAttributeValues": {":t": created}}},
        {"Put": {"TableName": tn, "Item": {"PK": db.acc_pk(account_id), "SK": f"OUTBOX#{sale_id}#RECEIPT", "kind": "RECEIPT",
                                            "saleId": sale_id, "accountId": account_id, "attempts": 0, "createdAt": created,
                                            "GSI2PK": "OUTBOX", "GSI2SK": f"{now:012d}#{account_id}#{sale_id}#RECEIPT"}}},
    ]
    if is_over:
        items.append({"Put": {"TableName": tn, "Item": {
            "PK": db.acc_pk(account_id), "SK": f"ALERT#{now:012d}#{tx_id}", "saleId": sale_id, "reason": "OVERPAYMENT",
            "amountCents": amount, "peyTransactionId": tx_id, "trackingKey": None, "channel": kind, "createdAt": created}}})
    try:
        db.client().transact_write_items(TransactItems=items)
    except db.client().exceptions.TransactionCanceledException:
        return {"ok": True, "duplicate": True, "reason": "TRANSACTION_ID"}
    sale = to_public(sale_item)
    events.publish(account_id, "channel.sale.paid", sale)
    if is_over:
        events.publish(account_id, "channel.sale.overpayment", {
            "saleId": sale_id, "merchantId": account_id, "channel": kind, "peyTransactionId": tx_id,
            "amountCents": _int(amount), "trackingKey": None, "reason": "OVERPAYMENT"})
    events.publish(account_id, "ledger.updated", {"merchantId": account_id, "date": ids.local_date(now)})
    return {"ok": True, "result": "RECORDED", "saleId": sale_id}
