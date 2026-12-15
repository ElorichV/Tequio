"""La Libreta: efectivo + CoDi de mostrador + canales WordPress y Shopify."""
from __future__ import annotations

import re

from boto3.dynamodb.conditions import Key

from . import config, db, events, ids
from .auth import Principal
from .http import ApiError
from .sales import _counter_update, _int, merchant_id_hash, to_public

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CAP_DIGITAL_UDIS = 12000
CAP_TOTAL_UDIS = 15000


def add_cash(p: Principal, body: dict) -> dict:
    p.require("cash:write")
    account_id = p.same_account(body.get("merchantId"))
    amount = body.get("amountCents")
    if not isinstance(amount, int) or isinstance(amount, bool) or not 1 <= amount <= 10_000_000:
        raise ApiError(400, "INVALID_AMOUNT")
    kind = body.get("type", "CASH_IN")
    if kind not in ("CASH_IN", "CASH_OUT"):
        raise ApiError(400, "INVALID_TYPE")
    note = re.sub(r"\s+", " ", str(body.get("note") or "")).strip()[:80]
    now = ids.now_ts()
    entry_id = ids.ulid()
    created = ids.iso(now)
    entry = {"entryId": entry_id, "merchantId": account_id, "type": kind, "amountCents": amount, "note": note,
             "createdAt": created, "createdBy": p.user_id}
    field = "cashInCents" if kind == "CASH_IN" else "cashOutCents"
    db.client().transact_write_items(TransactItems=[
        {"Put": {"TableName": config.table_name(), "Item": {
            "PK": db.acc_pk(account_id), "SK": f"CASH#{entry_id}", **entry,
            "GSI1PK": f"LEDGER#{account_id}#{ids.local_date(now)}", "GSI1SK": f"{created}#{entry_id}"}}},
        _counter_update(account_id, f"DAY#{ids.local_date(now)}", {field: amount}),
    ])
    events.publish(account_id, "ledger.updated", {"merchantId": account_id, "date": ids.local_date(now)})
    return entry


def _item_view(item: dict) -> dict:
    if item["SK"].startswith("CASH#"):
        return {"kind": "CASH", "id": item["entryId"], "channel": "CASH", "status": item["type"],
                "amountCents": _int(item["amountCents"]), "label": item.get("note") or "Efectivo", "at": item["createdAt"]}
    sale = to_public(item)
    return {"kind": "SALE", "id": sale["saleId"], "channel": sale["channel"], "status": sale["status"],
            "amountCents": sale["amountCents"], "label": sale["concept"], "at": sale["createdAt"]}


def summary(p: Principal, merchant_id: str | None, date: str | None) -> dict:
    p.require("ledger:read")
    account_id = p.same_account(merchant_id)
    date = date or ids.local_date()
    if not DATE_RE.match(date):
        raise ApiError(400, "INVALID_DATE")
    day = db.get(db.acc_pk(account_id), f"DAY#{date}") or {}
    month = db.get(db.acc_pk(account_id), f"MONTH#{date[:7]}") or {}
    profile = db.get(db.acc_pk(account_id), "PROFILE") or {}
    recent = db.query_index("GSI1", "GSI1PK", f"LEDGER#{account_id}#{date}", limit=50, forward=False)

    def g(k: str) -> int:
        return _int(day.get(k))

    codi, cin, cout = g("codiCents"), g("cashInCents"), g("cashOutCents")
    month_digital = _int(month.get("digitalCents"))
    udi = config.udi_value_mxn()
    return {
        "merchantId": account_id,
        "date": date,
        "codiTotalCents": codi,
        "cashInCents": cin,
        "cashOutCents": cout,
        "netTotalCents": codi + cin - cout,
        "verifiedCodiCount": g("codiCount"),
        "deliveredCount": g("deliveredCount"),
        "monthlyDigitalCents": month_digital,
        "nivel2BisCapCents": int(CAP_DIGITAL_UDIS * udi * 100) if udi else 0,
        "byChannel": {
            "POS": {"codiCents": g("posCents"), "count": g("posCount")},
            "WORDPRESS": {"codiCents": g("wpCents"), "count": g("wpCount")},
            "SHOPIFY": {"codiCents": g("shCents"), "count": g("shCount")},
            "CASH": {"inCents": cin, "outCents": cout},
        },
        "nivel2Bis": {"monthDigitalCents": month_digital, "capDigitalUdis": CAP_DIGITAL_UDIS,
                      "capTotalUdis": CAP_TOTAL_UDIS, "udiValueMxn": udi},
        "reputation": {"merchantIdHash": profile.get("merchantIdHash") or merchant_id_hash(account_id),
                       "onchainReceipts": _int(profile.get("onchainReceipts")),
                       "onchainDeliveries": _int(profile.get("onchainDeliveries"))},
        "simulatedCents": g("simCents"),
        "recentItems": [_item_view(i) for i in recent],
    }


def list_sales(p: Principal, date: str | None) -> list[dict]:
    p.require("sales:read")
    date = date or ids.local_date()
    if not DATE_RE.match(date):
        raise ApiError(400, "INVALID_DATE")
    items = db.table().query(
        IndexName="GSI1",
        KeyConditionExpression=Key("GSI1PK").eq(f"LEDGER#{p.account_id}#{date}"),
        ScanIndexForward=False, Limit=100,
    ).get("Items", [])
    return [to_public(i, p.role) for i in items if i["SK"].startswith("SALE#")]


def alerts(p: Principal) -> list[dict]:
    p.require("ledger:read")
    out = []
    for i in db.query_prefix(db.acc_pk(p.account_id), "ALERT#", limit=50, forward=False):
        out.append({"saleId": i["saleId"], "merchantId": p.account_id, "channel": i.get("channel", "POS"),
                    "peyTransactionId": i["peyTransactionId"], "amountCents": _int(i["amountCents"]),
                    "trackingKey": i.get("trackingKey"), "reason": i["reason"], "createdAt": i.get("createdAt")})
    return out
