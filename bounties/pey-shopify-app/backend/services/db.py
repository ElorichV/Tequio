"""Acceso a DynamoDB (PeyShopifyBountyTable) con diseno single-table."""
from __future__ import annotations

import os
import time
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key


def table():
    ddb = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1"))
    return ddb.Table(os.environ.get("TABLE_NAME", "PeyShopifyBountyTable"))


def create_table_for_tests(name: str = "PeyShopifyBountyTable"):
    ddb = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1"))
    tbl = ddb.create_table(
        TableName=name,
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    tbl.wait_until_exists()
    return tbl


def save_shop(shop: dict[str, Any]) -> None:
    table().put_item(Item={"PK": f"SHOP#{shop['shopDomain']}", "SK": "CONFIG", **shop})


def get_shop(shop_domain: str) -> dict[str, Any] | None:
    return table().get_item(Key={"PK": f"SHOP#{shop_domain}", "SK": "CONFIG"}).get("Item")


def delete_shop(shop_domain: str) -> None:
    t = table()
    t.delete_item(Key={"PK": f"SHOP#{shop_domain}", "SK": "CONFIG"})
    resp = t.query(KeyConditionExpression=Key("PK").eq(f"SHOP#{shop_domain}"))
    for item in resp.get("Items", []):
        t.delete_item(Key={"PK": item["PK"], "SK": item["SK"]})


def save_charge(charge: dict[str, Any]) -> None:
    t = table()
    t.put_item(Item={"PK": f"CHARGE#{charge['chargeId']}", "SK": "META", **charge})
    t.put_item(
        Item={
            "PK": f"SHOP#{charge['shopDomain']}",
            "SK": f"CHARGE#{charge['createdAt']}#{charge['chargeId']}",
            "chargeId": charge["chargeId"],
            "shopifyOrderGid": charge["shopifyOrderGid"],
            "orderNumber": charge.get("orderNumber", ""),
            "amountCents": charge["amountCents"],
            "status": charge["status"],
        }
    )
    if charge.get("codiQrId"):
        t.put_item(
            Item={
                "PK": f"QR#{charge['codiQrId']}",
                "SK": "CHARGE",
                "chargeId": charge["chargeId"],
                "shopDomain": charge["shopDomain"],
            }
        )


def get_charge(charge_id: str) -> dict[str, Any] | None:
    return table().get_item(Key={"PK": f"CHARGE#{charge_id}", "SK": "META"}).get("Item")


def lookup_charge_by_qr(codi_qr_id: str) -> str | None:
    item = table().get_item(Key={"PK": f"QR#{codi_qr_id}", "SK": "CHARGE"}).get("Item")
    return item["chargeId"] if item else None


def update_charge_status(charge_id: str, shop_domain: str, created_at: str, status: str, extra: dict[str, Any] | None = None) -> None:
    t = table()
    expr = ["#st = :st", "updatedAt = :ua"]
    names = {"#st": "status"}
    vals: dict[str, Any] = {":st": status, ":ua": int(time.time())}
    for k, v in (extra or {}).items():
        expr.append(f"{k} = :{k}")
        vals[f":{k}"] = v
    t.update_item(
        Key={"PK": f"CHARGE#{charge_id}", "SK": "META"},
        UpdateExpression="SET " + ", ".join(expr),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=vals,
    )
    t.update_item(
        Key={"PK": f"SHOP#{shop_domain}", "SK": f"CHARGE#{created_at}#{charge_id}"},
        UpdateExpression="SET #st = :st",
        ExpressionAttributeNames={"#st": "status"},
        ExpressionAttributeValues={":st": status},
    )


def list_shop_charges(shop_domain: str, limit: int = 50) -> list[dict[str, Any]]:
    resp = table().query(
        KeyConditionExpression=Key("PK").eq(f"SHOP#{shop_domain}") & Key("SK").begins_with("CHARGE#"),
        ScanIndexForward=False,
        Limit=limit,
    )
    return resp.get("Items", [])


def mark_webhook_once(webhook_id: str) -> bool:
    ttl = int(time.time()) + 30 * 86400
    try:
        table().put_item(
            Item={"PK": f"WH#{webhook_id}", "SK": "DEDUP", "ttl": ttl},
            ConditionExpression="attribute_not_exists(PK)",
        )
        return True
    except table().meta.client.exceptions.ConditionalCheckFailedException:
        return False


def _to_ddb(val: Any) -> Any:
    if isinstance(val, float):
        return Decimal(str(val))
    if isinstance(val, dict):
        return {k: _to_ddb(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_to_ddb(v) for v in val]
    return val


def _sanitize_tx_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Minimiza datos personales (LFPDPPP): nunca persiste CLABE completa ni correo del pagador."""
    meta = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    clabe = str(meta.get("clabe") or "")
    out: dict[str, Any] = {
        "type": payload.get("type") or payload.get("event") or "",
        "transactionId": str(payload.get("transactionId") or ""),
        "codiQrId": str(payload.get("codiQrId") or payload.get("qrId") or ""),
        "amount": payload.get("amount"),
        "numRef": str(payload.get("numRef") or ""),
        "datePaid": payload.get("datePaid"),
        "trackingKey": str(payload.get("trackingKey") or meta.get("trackingKey") or ""),
        "bankCode": meta.get("bankCode"),
    }
    if len(clabe) >= 4:
        out["payerClabeLast4"] = clabe[-4:]
    return _to_ddb({k: v for k, v in out.items() if v not in (None, "")})


def record_transaction_once(tx_id: str, charge_id: str, payload: dict[str, Any]) -> bool:
    try:
        table().put_item(
            Item={
                "PK": f"TX#{tx_id}",
                "SK": "PAYMENT",
                "chargeId": charge_id,
                "createdAt": int(time.time()),
                "payload": _sanitize_tx_payload(payload),
            },
            ConditionExpression="attribute_not_exists(PK)",
        )
        return True
    except table().meta.client.exceptions.ConditionalCheckFailedException:
        return False


def log_compliance_event(topic: str, shop_domain: str, payload: dict[str, Any]) -> None:
    table().put_item(
        Item={
            "PK": f"COMPLIANCE#{shop_domain}",
            "SK": f"{int(time.time())}#{topic}",
            "topic": topic,
            "payload": _to_ddb(payload),
        }
    )
