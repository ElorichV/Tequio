"""Acceso a TequioTable (single-table). Mapa de llaves:

PK                         SK                          uso
ACCOUNT#<acc>              PROFILE                     perfil del comercio
ACCOUNT#<acc>              MEMBER#<userId>             rol; GSI1PK=USER#<userId>
ACCOUNT#<acc>              BANK#<bankAccountId>        CLABE (solo últimos 4)
ACCOUNT#<acc>              CREDENTIALS                 estado de la llave de pey (la llave vive en SSM)
ACCOUNT#<acc>              CHANNEL#<channelId>         canal POS/WORDPRESS/SHOPIFY
ACCOUNT#<acc>              SALE#<saleId>               venta; GSI1PK=LEDGER#<acc>#<fecha>; GSI2PK=PENDING_SALE (disperso)
ACCOUNT#<acc>              CASH#<entryId>              efectivo; GSI1PK=LEDGER#<acc>#<fecha>
ACCOUNT#<acc>              DAY#<fecha> / MONTH#<mes>   contadores de la libreta
ACCOUNT#<acc>              ALERT#<ts>#<txId>           sobrepago, monto distinto, pago tardío
ACCOUNT#<acc>              OUTBOX#<saleId>#<kind>      anclaje pendiente; GSI2PK=OUTBOX
ACCOUNT#<acc>              WSCONN#<connId>             conexiones WebSocket
ACCOUNT#<acc>              RATE#<hora>                 límite de ventas por hora
USER#<userId>              PROFILE                     loginHandle + hash del PIN
LOGIN#<handle>             USER                        handle único
SESSION#<sha256>           SESSION                     sesión opaca (TTL)
WSTICKET#<sha256>          TICKET                      ticket WebSocket de 60 s (TTL)
PAIR#<code>                PAIR                        código de vinculación de 120 s (TTL)
WSCONN#<connId>            CONN                        conexión -> cuenta
QR#<codiQrId> / PN#<txId>  SALE                        búsqueda de la venta desde el webhook
CHANNELID#<channelId>      CHANNEL                     canal -> cuenta
TX#<transactionId>         TX                          idempotencia por pago
WH#<webhook-id>            WH                          idempotencia por entrega de webhook (TTL)
"""
from __future__ import annotations

import os
from functools import lru_cache

import boto3
from boto3.dynamodb.conditions import Key

from . import config


@lru_cache(maxsize=1)
def _resource():
    return boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def table():
    return _resource().Table(config.table_name())


def client():
    return _resource().meta.client


def reset_cache() -> None:
    _resource.cache_clear()


def acc_pk(account_id: str) -> str:
    return f"ACCOUNT#{account_id}"


def get(pk: str, sk: str, consistent: bool = True) -> dict | None:
    return table().get_item(Key={"PK": pk, "SK": sk}, ConsistentRead=consistent).get("Item")


def put_new(item: dict) -> bool:
    """Put condicional. False si la llave ya existía."""
    try:
        table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
        return True
    except client().exceptions.ConditionalCheckFailedException:
        return False


def query_prefix(pk: str, sk_prefix: str, limit: int | None = None, forward: bool = True) -> list[dict]:
    kwargs = {"KeyConditionExpression": Key("PK").eq(pk) & Key("SK").begins_with(sk_prefix), "ScanIndexForward": forward}
    if limit:
        kwargs["Limit"] = limit
    items: list[dict] = []
    while True:
        resp = table().query(**kwargs)
        items.extend(resp.get("Items", []))
        if (limit and len(items) >= limit) or "LastEvaluatedKey" not in resp:
            return items[:limit] if limit else items
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]


def query_index(index: str, pk_name: str, pk_value: str, sk_cond=None, limit: int | None = None, forward: bool = True) -> list[dict]:
    cond = Key(pk_name).eq(pk_value)
    if sk_cond is not None:
        cond = cond & sk_cond
    kwargs = {"IndexName": index, "KeyConditionExpression": cond, "ScanIndexForward": forward}
    if limit:
        kwargs["Limit"] = limit
    items: list[dict] = []
    while True:
        resp = table().query(**kwargs)
        items.extend(resp.get("Items", []))
        if (limit and len(items) >= limit) or "LastEvaluatedKey" not in resp:
            return items[:limit] if limit else items
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]


def create_table(name: str | None = None) -> None:
    """Para pruebas y el runner local (moto). En AWS la tabla la crea CDK."""
    _resource().create_table(
        TableName=name or config.table_name(),
        BillingMode="PAY_PER_REQUEST",
        KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
        AttributeDefinitions=[
            {"AttributeName": n, "AttributeType": "S"} for n in ("PK", "SK", "GSI1PK", "GSI1SK", "GSI2PK", "GSI2SK")
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": idx,
                "KeySchema": [{"AttributeName": f"{idx}PK", "KeyType": "HASH"}, {"AttributeName": f"{idx}SK", "KeyType": "RANGE"}],
                "Projection": {"ProjectionType": "ALL"},
            }
            for idx in ("GSI1", "GSI2")
        ],
    )
