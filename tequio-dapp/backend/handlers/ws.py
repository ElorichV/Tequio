"""API Gateway WebSocket: $connect?ticket=..., $disconnect, $default (ping)."""
import json

from tequio import auth, db, ids
from tequio.http import ApiError

CONN_TTL = 3 * 3600


def connect(connection_id: str, ticket: str | None) -> auth.Principal:
    p = auth.consume_ws_ticket(ticket)
    exp = ids.now_ts() + CONN_TTL
    db.table().put_item(Item={"PK": db.acc_pk(p.account_id), "SK": f"WSCONN#{connection_id}", "userId": p.user_id,
                              "role": p.role, "ttl": exp})
    db.table().put_item(Item={"PK": f"WSCONN#{connection_id}", "SK": "CONN", "accountId": p.account_id, "ttl": exp})
    return p


def disconnect(connection_id: str) -> None:
    item = db.get(f"WSCONN#{connection_id}", "CONN")
    if item:
        db.table().delete_item(Key={"PK": db.acc_pk(item["accountId"]), "SK": f"WSCONN#{connection_id}"})
        db.table().delete_item(Key={"PK": f"WSCONN#{connection_id}", "SK": "CONN"})


def handler(event, context=None):
    ctx = event.get("requestContext") or {}
    route, conn = ctx.get("routeKey"), ctx.get("connectionId")
    if route == "$connect":
        try:
            connect(conn, (event.get("queryStringParameters") or {}).get("ticket"))
        except ApiError:
            return {"statusCode": 401}
        return {"statusCode": 200}
    if route == "$disconnect":
        disconnect(conn)
        return {"statusCode": 200}
    return {"statusCode": 200, "body": json.dumps({"type": "pong", "ts": ids.now_ts()})}
