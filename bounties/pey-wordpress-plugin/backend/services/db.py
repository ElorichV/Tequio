"""Acceso a DynamoDB (PeyWpBountyTable) con diseno single-table."""
from __future__ import annotations

import os
import time
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key


def table():
    ddb = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1"))
    return ddb.Table(os.environ.get("TABLE_NAME", "PeyWpBountyTable"))


def create_table_for_tests(name: str = "PeyWpBountyTable"):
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


def save_site(site: dict[str, Any]) -> None:
    table().put_item(
        Item={
            "PK": f"SITE#{site['siteId']}",
            "SK": "CONFIG",
            **site,
        }
    )


def get_site(site_id: str) -> dict[str, Any] | None:
    resp = table().get_item(Key={"PK": f"SITE#{site_id}", "SK": "CONFIG"})
    return resp.get("Item")


def save_charge(charge: dict[str, Any]) -> None:
    t = table()
    t.put_item(Item={"PK": f"CHARGE#{charge['chargeId']}", "SK": "META", **charge})
    t.put_item(
        Item={
            "PK": f"SITE#{charge['siteId']}",
            "SK": f"CHARGE#{charge['createdAt']}#{charge['chargeId']}",
            "chargeId": charge["chargeId"],
            "orderId": charge["orderId"],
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
                "siteId": charge["siteId"],
            }
        )
    if charge.get("paymentLinkId"):
        t.put_item(
            Item={
                "PK": f"LINK#{charge['paymentLinkId']}",
                "SK": "CHARGE",
                "chargeId": charge["chargeId"],
                "siteId": charge["siteId"],
            }
        )


def get_charge(charge_id: str) -> dict[str, Any] | None:
    resp = table().get_item(Key={"PK": f"CHARGE#{charge_id}", "SK": "META"})
    return resp.get("Item")


def lookup_charge_by_qr(codi_qr_id: str) -> str | None:
    resp = table().get_item(Key={"PK": f"QR#{codi_qr_id}", "SK": "CHARGE"})
    item = resp.get("Item")
    return item["chargeId"] if item else None


def lookup_charge_by_link(payment_link_id: str) -> str | None:
    resp = table().get_item(Key={"PK": f"LINK#{payment_link_id}", "SK": "CHARGE"})
    item = resp.get("Item")
    return item["chargeId"] if item else None


def update_charge_status(charge_id: str, site_id: str, created_at: str, status: str, extra: dict[str, Any] | None = None) -> None:
    t = table()
    expr_parts = ["#st = :st", "updatedAt = :ua"]
    names = {"#st": "status"}
    vals: dict[str, Any] = {":st": status, ":ua": int(time.time())}
    for k, v in (extra or {}).items():
        expr_parts.append(f"{k} = :{k}")
        vals[f":{k}"] = v
    t.update_item(
        Key={"PK": f"CHARGE#{charge_id}", "SK": "META"},
        UpdateExpression="SET " + ", ".join(expr_parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=vals,
    )
    t.update_item(
        Key={"PK": f"SITE#{site_id}", "SK": f"CHARGE#{created_at}#{charge_id}"},
        UpdateExpression="SET #st = :st",
        ExpressionAttributeNames={"#st": "status"},
        ExpressionAttributeValues={":st": status},
    )


def mark_webhook_once(webhook_id: str) -> bool:
    """Devuelve True si es la primera vez que se procesa webhook_id; False si es duplicado."""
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
        "paymentLinkId": str(payload.get("paymentLinkId") or ""),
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


def list_site_charges(site_id: str, limit: int = 50) -> list[dict[str, Any]]:
    resp = table().query(
        KeyConditionExpression=Key("PK").eq(f"SITE#{site_id}") & Key("SK").begins_with("CHARGE#"),
        ScanIndexForward=False,
        Limit=limit,
    )
    return resp.get("Items", [])
