"""Ventas CoDi de mostrador y la única función que marca una venta como pagada: apply_payment."""
from __future__ import annotations

import logging
import re
import secrets
from decimal import Decimal

from . import config, db, events, ids, keccak, pey, tickets
from .auth import Principal
from .http import ApiError

log = logging.getLogger(__name__)

FIRST_PAYMENT_STATES = {"PENDING", "EXPIRED", "AMOUNT_MISMATCH"}
PAID_STATES = {"PAID", "PAID_LATE"}
PHONE_RE = re.compile(r"^[0-9]{10}$")
CHANNEL_COUNTERS = {"POS": "pos", "WORDPRESS": "wp", "SHOPIFY": "sh"}


def max_sale_cents() -> int:
    return int(config.env("MAX_SALE_CENTS", "800000"))


def _int(v) -> int:
    return int(v) if isinstance(v, (int, Decimal)) else int(v or 0)


def empty_onchain() -> dict:
    return {"status": "NONE", "chainId": 84532, "saleHash": None, "receiptTxHash": None, "deliveryTxHash": None,
            "explorerUrl": None, "deliveryExplorerUrl": None}


def to_public(item: dict, role: str | None = None) -> dict:
    status = item["status"]
    onchain = dict(empty_onchain(), **(item.get("onchain") or {}))
    onchain["chainId"] = 84532
    show_otp = status in PAID_STATES and role in (None, "OWNER", "CASHIER")
    return {
        "saleId": item["saleId"],
        "merchantId": item["accountId"],
        "channel": item.get("channel", "POS"),
        "status": status,
        "method": item.get("method", "CODI_QR"),
        "amountCents": _int(item["amountCents"]),
        "amountMxn": pey.cents_to_mxn(_int(item["amountCents"])),
        "concept": item.get("concept", ""),
        "numRef": item.get("numRef", ""),
        "codiQrId": item.get("codiQrId"),
        "qrString": item.get("qrString") if status == "PENDING" else None,
        "qrImage": item.get("qrImage") if status == "PENDING" else None,
        "expiresAt": _int(item.get("expiresAt")),
        "requireOtp": bool(item.get("requireOtp")),
        "mode": item.get("mode", config.pey_mode()),
        "simulated": bool(item.get("simulated")),
        "createdAt": item.get("createdAt"),
        "peyTransactionId": item.get("peyTransactionId"),
        "trackingKey": item.get("trackingKey"),
        "paidAt": item.get("paidAt"),
        "deliveryOtp": item.get("deliveryOtp") if show_otp and item.get("requireOtp") else None,
        "deliveredAt": item.get("deliveredAt"),
        "overpaymentCount": _int(item.get("overpaymentCount")),
        "ticketFolio": item.get("ticketFolio"),
        "ticketToken": item.get("ticketToken"),
        "ticketUrl": item.get("ticketUrl"),
        "fiscalStatus": item.get("fiscalStatus"),
        "last4Clabe": item.get("last4Clabe"),
        "onchain": onchain,
    }


def get_sale(account_id: str, sale_id: str) -> dict | None:
    return db.get(db.acc_pk(account_id), f"SALE#{sale_id}")


def account_profile(account_id: str) -> dict:
    prof = db.get(db.acc_pk(account_id), "PROFILE")
    if not prof:
        raise ApiError(404, "ACCOUNT_NOT_FOUND")
    return prof


def _rate_limit(account_id: str) -> None:
    hour = ids.now_ts() // 3600
    resp = db.table().update_item(
        Key={"PK": db.acc_pk(account_id), "SK": f"RATE#{hour}"},
        UpdateExpression="ADD #c :one SET #t = :ttl",
        ExpressionAttributeNames={"#c": "count", "#t": "ttl"},
        ExpressionAttributeValues={":one": 1, ":ttl": (hour + 2) * 3600},
        ReturnValues="UPDATED_NEW",
    )
    if _int(resp["Attributes"]["count"]) > config.sales_per_hour_limit():
        raise ApiError(429, "RATE_LIMITED")


def _default_bank_account(account_id: str) -> str | None:
    for item in db.query_prefix(db.acc_pk(account_id), "BANK#"):
        if item.get("isDefault") and item.get("codiStatus") == "ACTIVE":
            return item["bankAccountId"]
    return None


def create_sale(p: Principal, body: dict) -> dict:
    p.require("sales:write")
    account_id = p.same_account(body.get("merchantId"))
    profile = account_profile(account_id)

    amount = body.get("amountCents")
    if not isinstance(amount, int) or isinstance(amount, bool) or amount < 1 or amount > max_sale_cents():
        raise ApiError(400, "INVALID_AMOUNT")
    policy = profile.get("demoPolicy") or None
    if policy and amount > _int(policy.get("maxAmountCents")):
        raise ApiError(422, "DEMO_AMOUNT_LIMIT", f"maxAmountCents={_int(policy.get('maxAmountCents'))}")
    method = body.get("method", "CODI_QR")
    if method not in ("CODI_QR", "CODI_PN"):
        raise ApiError(400, "INVALID_METHOD")
    phone = body.get("phoneNumber")
    if method == "CODI_PN" and not (isinstance(phone, str) and PHONE_RE.match(phone)):
        raise ApiError(400, "INVALID_PHONE")
    concept = pey.clean_concept(str(body.get("concept") or ""))
    require_otp = body.get("requireOtp", True) is not False

    bank_id = body.get("bankAccountId")
    if bank_id:
        bank = db.get(db.acc_pk(account_id), f"BANK#{bank_id}")
        if not bank or bank.get("codiStatus") != "ACTIVE":
            raise ApiError(409, "BANK_ACCOUNT_NOT_ACTIVE")
    else:
        bank_id = _default_bank_account(account_id)

    _rate_limit(account_id)
    sale_id = ids.ulid()
    num_ref = ids.num_ref()
    expiration = config.qr_expiration_seconds()
    meta = {"saleId": sale_id, "accountId": account_id, "channel": "POS"}
    client = pey.client_for(account_id)
    try:
        if method == "CODI_QR":
            res = client.create_qr(amount_cents=amount, concept=concept, num_ref=num_ref, expiration=expiration,
                                   bank_account_id=bank_id, metadata=meta)
        else:
            res = client.create_pn(amount_cents=amount, phone_number=phone, concept=concept, num_ref=num_ref,
                                   expiration=expiration, bank_account_id=bank_id, metadata=meta)
    except pey.PeyError as exc:
        log.warning("pey create failed status=%s request_id=%s", exc.status, exc.request_id)
        if exc.status == 412:
            raise ApiError(412, "PEY_CREDENTIALS_MISSING") from None
        raise ApiError(502, "PEY_ERROR", exc.message) from None

    now = ids.now_ts()
    created = ids.iso(now)
    mode = config.pey_mode()
    item = {
        "PK": db.acc_pk(account_id), "SK": f"SALE#{sale_id}",
        "saleId": sale_id, "accountId": account_id, "channel": "POS", "status": "PENDING", "method": method,
        "amountCents": amount, "concept": concept, "numRef": num_ref, "expiresAt": now + expiration,
        "requireOtp": require_otp, "mode": mode, "simulated": mode == "mock", "createdAt": created, "createdBy": p.user_id,
        "bankAccountId": bank_id, "overpaymentCount": 0, "onchain": empty_onchain(), "otpAttempts": 0,
        "amountSalt": "0x" + secrets.token_hex(32),
        "GSI1PK": f"LEDGER#{account_id}#{ids.local_date(now)}", "GSI1SK": f"{created}#{sale_id}",
        "GSI2PK": "PENDING_SALE", "GSI2SK": f"{now + expiration:012d}#{account_id}#{sale_id}",
    }
    lookups = []
    if method == "CODI_QR":
        item.update(codiQrId=res.get("id"), qrString=res.get("qrString"), qrImage=res.get("qrImage"))
        lookups.append(f"QR#{res.get('id')}")
    else:
        item.update(codiPnId=res.get("codiId"), pnTransactionId=res.get("transactionId"), codiQrId=None)
        lookups += [f"PN#{res.get('codiId')}", f"PN#{res.get('transactionId')}"]
    item = {k: v for k, v in item.items() if v is not None or k in ("codiQrId", "bankAccountId")}
    db.table().put_item(Item=item)
    for pk in lookups:
        if pk and not pk.endswith("#None"):
            db.table().put_item(Item={"PK": pk, "SK": "SALE", "accountId": account_id, "saleId": sale_id})
    sale = to_public(item)
    events.publish(account_id, "sale.created", sale)
    return sale


def find_sale_for_payment(account_id: str, payload: dict) -> dict | None:
    meta = (payload.get("metadata") or {}).get("externalMetadata") or {}
    if meta.get("saleId") and meta.get("accountId") == account_id:
        sale = get_sale(account_id, str(meta["saleId"]))
        if sale:
            return sale
    for key in (f"QR#{payload.get('codiQrId')}", f"PN#{payload.get('codiId')}", f"PN#{payload.get('transactionId')}"):
        if key.endswith("#None"):
            continue
        ref = db.get(key, "SALE")
        if ref and ref["accountId"] == account_id:
            return get_sale(account_id, ref["saleId"])
    return None


def _counter_update(account_id: str, sk: str, adds: dict, sets: dict | None = None) -> dict:
    names, values, parts = {}, {}, []
    for i, (k, v) in enumerate(adds.items()):
        names[f"#a{i}"] = k
        values[f":a{i}"] = v
        parts.append(f"#a{i} :a{i}")
    expr = "ADD " + ", ".join(parts)
    if sets:
        sparts = []
        for i, (k, v) in enumerate(sets.items()):
            names[f"#s{i}"] = k
            values[f":s{i}"] = v
            sparts.append(f"#s{i} = :s{i}")
        expr += " SET " + ", ".join(sparts)
    return {"Update": {"TableName": config.table_name(), "Key": {"PK": db.acc_pk(account_id), "SK": sk},
                       "UpdateExpression": expr, "ExpressionAttributeNames": names, "ExpressionAttributeValues": values}}


def ledger_adds(channel: str, amount_cents: int, real: bool) -> tuple[dict, dict]:
    """Contadores del día y del mes. Lo simulado en live va a contadores aparte y no suma a la libreta real."""
    if not real:
        return {"simCents": amount_cents, "simCount": 1}, {}
    prefix = CHANNEL_COUNTERS[channel]
    return ({"codiCents": amount_cents, "codiCount": 1, f"{prefix}Cents": amount_cents, f"{prefix}Count": 1},
            {"digitalCents": amount_cents})


def apply_payment(account_id: str, *, sale: dict, transaction_id: str, amount_cents: int, tracking_key: str | None,
                  paid_at: str | None, source: str, simulated: bool) -> str:
    """Aplica un pago confirmado (webhook firmado o conciliación). Devuelve el resultado.

    Idempotente por TX#<transactionId>. Todo se escribe en una sola transacción de DynamoDB.
    """
    if not transaction_id:
        raise ApiError(400, "MISSING_TRANSACTION_ID")
    real = not (simulated and config.pey_mode() == "live")
    now = ids.now_ts()
    for _ in range(3):
        if db.get(f"TX#{transaction_id}", "TX"):
            return "DUPLICATE"
        sale = get_sale(account_id, sale["saleId"]) or sale
        prev = sale["status"]
        expected = _int(sale["amountCents"])
        if prev in FIRST_PAYMENT_STATES and amount_cents == expected:
            late = prev == "EXPIRED" or now > _int(sale["expiresAt"])
            result = "PAID_LATE" if late else "PAID"
        elif prev in ("PENDING", "EXPIRED"):
            result = "AMOUNT_MISMATCH"
        else:
            result = "OVERPAYMENT"

        sale_key = {"PK": db.acc_pk(account_id), "SK": f"SALE#{sale['saleId']}"}
        items: list[dict] = [{"Put": {
            "TableName": config.table_name(),
            "Item": {"PK": f"TX#{transaction_id}", "SK": "TX", "accountId": account_id, "saleId": sale["saleId"],
                     "amountCents": amount_cents, "result": result, "source": source, "at": ids.iso(now)},
            "ConditionExpression": "attribute_not_exists(PK)",
        }}]
        if result in PAID_STATES:
            last4 = ""
            if sale.get("bankAccountId"):
                b_item = db.get(db.acc_pk(account_id), f"BANK#{sale['bankAccountId']}")
                last4 = str((b_item or {}).get("clabeLast4") or "")
            tkt = tickets.create_ticket(
                account_id,
                sale_id=sale["saleId"],
                transaction_id=transaction_id,
                num_ref=str(sale.get("numRef") or ""),
                tracking_key=tracking_key,
                amount_cents=amount_cents,
                date_paid=paid_at or ids.iso(now),
                last4_clabe=last4,
                concept=str(sale.get("concept") or ""),
                platform="tequio_android",
            )
            tkt_token = tkt["ticket_url"].split("token=", 1)[-1]
            values = {":st": result, ":prev": prev, ":tx": transaction_id, ":tk": tracking_key or "",
                      ":pa": paid_at or ids.iso(now), ":on": "PENDING_RELAY",
                      ":tf": tkt["ticket_folio"], ":tt": tkt_token, ":tu": tkt["ticket_url"],
                      ":fs": tkt["fiscal_status"], ":l4": last4}
            expr = ("SET #st = :st, peyTransactionId = :tx, trackingKey = :tk, paidAt = :pa, onchain.#ons = :on, "
                    "ticketFolio = :tf, ticketToken = :tt, ticketUrl = :tu, fiscalStatus = :fs, last4Clabe = :l4 "
                    "REMOVE GSI2PK, GSI2SK")
            if sale.get("requireOtp"):
                values[":otp"] = ids.otp6()
                expr = expr.replace("onchain.#ons = :on", "onchain.#ons = :on, deliveryOtp = :otp")
            if simulated:
                # Un pago simulado en live deja la venta marcada SIMULADO para que ninguna pantalla lo muestre como real.
                values[":sim"] = True
                expr = expr.replace("paidAt = :pa", "paidAt = :pa, simulated = :sim")
            items.append({"Update": {"TableName": config.table_name(), "Key": sale_key, "UpdateExpression": expr,
                                     "ConditionExpression": "#st = :prev",
                                     "ExpressionAttributeNames": {"#st": "status", "#ons": "status"},
                                     "ExpressionAttributeValues": values}})
            items.append({"Put": {"TableName": config.table_name(), "Item": {
                "PK": db.acc_pk(account_id), "SK": f"OUTBOX#{sale['saleId']}#RECEIPT", "kind": "RECEIPT",
                "saleId": sale["saleId"], "accountId": account_id, "attempts": 0, "createdAt": ids.iso(now),
                "GSI2PK": "OUTBOX", "GSI2SK": f"{now:012d}#{account_id}#{sale['saleId']}#RECEIPT"}}})
        elif result == "AMOUNT_MISMATCH":
            items.append({"Update": {"TableName": config.table_name(), "Key": sale_key,
                                     "UpdateExpression": "SET #st = :st REMOVE GSI2PK, GSI2SK",
                                     "ConditionExpression": "#st = :prev",
                                     "ExpressionAttributeNames": {"#st": "status"},
                                     "ExpressionAttributeValues": {":st": result, ":prev": prev}}})
        else:
            items.append({"Update": {"TableName": config.table_name(), "Key": sale_key,
                                     "UpdateExpression": "ADD overpaymentCount :one",
                                     "ConditionExpression": "#st = :prev",
                                     "ExpressionAttributeNames": {"#st": "status"},
                                     "ExpressionAttributeValues": {":one": 1, ":prev": prev}}})
        if result != "PAID":
            items.append({"Put": {"TableName": config.table_name(), "Item": {
                "PK": db.acc_pk(account_id), "SK": f"ALERT#{now:012d}#{transaction_id}",
                "saleId": sale["saleId"], "reason": "OVERPAYMENT" if result == "OVERPAYMENT" else result,
                "amountCents": amount_cents, "peyTransactionId": transaction_id, "trackingKey": tracking_key,
                "channel": sale.get("channel", "POS"), "createdAt": ids.iso(now)}}})
        day_adds, month_adds = ledger_adds(sale.get("channel", "POS"), amount_cents, real)
        items.append(_counter_update(account_id, f"DAY#{ids.local_date(now)}", day_adds))
        if month_adds:
            items.append(_counter_update(account_id, f"MONTH#{ids.local_date(now)[:7]}", month_adds))
        try:
            db.client().transact_write_items(TransactItems=items)
        except db.client().exceptions.TransactionCanceledException:
            continue  # TX# duplicado o la venta cambió de estado: se reevalúa
        _notify_payment(account_id, sale["saleId"], result, transaction_id, amount_cents, tracking_key)
        return result
    raise ApiError(409, "PAYMENT_CONFLICT")


def _notify_payment(account_id: str, sale_id: str, result: str, tx_id: str, amount_cents: int, tracking_key: str | None) -> None:
    sale = get_sale(account_id, sale_id)
    public = to_public(sale)
    if result in PAID_STATES:
        events.publish(account_id, "sale.paid", public)
    if result != "PAID":
        events.publish(account_id, "sale.overpayment", {
            "saleId": sale_id, "merchantId": account_id, "channel": sale.get("channel", "POS"), "peyTransactionId": tx_id,
            "amountCents": amount_cents, "trackingKey": tracking_key,
            "reason": "OVERPAYMENT" if result == "OVERPAYMENT" else result,
        })
    events.publish(account_id, "ledger.updated", {"merchantId": account_id, "date": ids.local_date()})


def deliver(p: Principal, sale_id: str, otp: str | None) -> dict:
    p.require("sales:deliver")
    sale = get_sale(p.account_id, sale_id)
    if not sale:
        raise ApiError(404, "SALE_NOT_FOUND")
    if sale["status"] == "DELIVERED":
        return to_public(sale, p.role)
    if sale["status"] not in PAID_STATES:
        raise ApiError(409, "SALE_NOT_PAID")
    if _int(sale.get("otpAttempts")) >= 5:
        raise ApiError(423, "OTP_LOCKED")
    if sale.get("requireOtp"):
        if not isinstance(otp, str) or not secrets.compare_digest(otp, str(sale.get("deliveryOtp") or "")):
            db.table().update_item(Key={"PK": db.acc_pk(p.account_id), "SK": f"SALE#{sale_id}"},
                                   UpdateExpression="ADD otpAttempts :one", ExpressionAttributeValues={":one": 1})
            raise ApiError(400, "INVALID_OTP")
    now = ids.now_ts()
    items = [{"Update": {
        "TableName": config.table_name(), "Key": {"PK": db.acc_pk(p.account_id), "SK": f"SALE#{sale_id}"},
        "UpdateExpression": "SET #st = :d, deliveredAt = :at, deliveredBy = :by",
        "ConditionExpression": "#st IN (:p1, :p2)", "ExpressionAttributeNames": {"#st": "status"},
        "ExpressionAttributeValues": {":d": "DELIVERED", ":at": ids.iso(now), ":by": p.user_id, ":p1": "PAID", ":p2": "PAID_LATE"},
    }}, _counter_update(p.account_id, f"DAY#{ids.local_date(now)}", {"deliveredCount": 1})]
    if sale.get("requireOtp"):
        items.append({"Put": {"TableName": config.table_name(), "Item": {
            "PK": db.acc_pk(p.account_id), "SK": f"OUTBOX#{sale_id}#DELIVERY", "kind": "DELIVERY", "saleId": sale_id,
            "accountId": p.account_id, "attempts": 0, "createdAt": ids.iso(now),
            "GSI2PK": "OUTBOX", "GSI2SK": f"{now:012d}#{p.account_id}#{sale_id}#DELIVERY"}}})
    try:
        db.client().transact_write_items(TransactItems=items)
    except db.client().exceptions.TransactionCanceledException:
        raise ApiError(409, "SALE_STATE_CHANGED") from None
    public = to_public(get_sale(p.account_id, sale_id), p.role)
    events.publish(p.account_id, "sale.delivered", public)
    events.publish(p.account_id, "ledger.updated", {"merchantId": p.account_id, "date": ids.local_date(now)})
    return public


def expire_sale(sale: dict) -> bool:
    try:
        db.table().update_item(
            Key={"PK": sale["PK"], "SK": sale["SK"]},
            UpdateExpression="SET #st = :e REMOVE GSI2PK, GSI2SK",
            ConditionExpression="#st = :p", ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={":e": "EXPIRED", ":p": "PENDING"},
        )
    except db.client().exceptions.ConditionalCheckFailedException:
        return False
    events.publish(sale["accountId"], "sale.expired", to_public(get_sale(sale["accountId"], sale["saleId"])))
    return True


def merchant_id_hash(account_id: str) -> str:
    return keccak.text_hash(f"tequio:account:{account_id}")
