"""Publica eventos WebSocket a las conexiones de una cuenta.

En AWS usa la API de administración de API Gateway. El runner local registra LOCAL_SINK.
Un fallo al notificar nunca rompe el cobro: la fuente de verdad es DynamoDB.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Callable

import boto3
from boto3.dynamodb.conditions import Key

from . import config, db, ids
from .http import dumps

log = logging.getLogger(__name__)

LOCAL_SINK: Callable[[str, dict], None] | None = None
_RECORDED: list[dict] = []


def recorded() -> list[dict]:
    """Eventos emitidos (útil en pruebas)."""
    return _RECORDED


def envelope(account_id: str, event_type: str, payload: dict) -> dict:
    return {"type": event_type, "merchantId": account_id, "ts": ids.now_ts(), "mode": config.pey_mode(), "payload": payload}


def publish(account_id: str, event_type: str, payload: dict) -> None:
    msg = envelope(account_id, event_type, payload)
    _RECORDED.append(msg)
    if len(_RECORDED) > 500:
        del _RECORDED[:250]
    try:
        if LOCAL_SINK is not None:
            LOCAL_SINK(account_id, msg)
            return
        url = config.ws_callback_url()
        if not url:
            return
        api = boto3.client("apigatewaymanagementapi", endpoint_url=url, region_name=os.environ.get("AWS_REGION", "us-east-1"))
        data = dumps(msg).encode()
        resp = db.table().query(KeyConditionExpression=Key("PK").eq(db.acc_pk(account_id)) & Key("SK").begins_with("WSCONN#"))
        for item in resp.get("Items", []):
            conn_id = item["SK"].split("#", 1)[1]
            try:
                api.post_to_connection(ConnectionId=conn_id, Data=data)
            except api.exceptions.GoneException:
                db.table().delete_item(Key={"PK": db.acc_pk(account_id), "SK": item["SK"]})
                db.table().delete_item(Key={"PK": f"WSCONN#{conn_id}", "SK": "CONN"})
    except Exception:  # noqa: BLE001 - notificar es best effort
        log.warning("ws publish failed type=%s", event_type, exc_info=True)


def loads(data: str) -> dict:
    return json.loads(data)
