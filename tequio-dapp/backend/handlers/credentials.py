"""PUT /api/credentials/pey. La llave va a SSM SecureString; DynamoDB solo guarda el estado y los últimos 4."""
import re

from tequio import auth, db, ids, secrets_store
from tequio.http import ApiError, dispatch, json_body, response

KEY_RE = re.compile(r"^[A-Za-z0-9_\-.]{16,200}$")
SECRET_RE = re.compile(r"^whsec_[A-Za-z0-9+/=]{20,200}$")


def _put(event):
    p = auth.principal(event)
    p.require("credentials:write")
    body = json_body(event)
    api_key = str(body.get("apiKey") or "")
    secret = body.get("webhookSecret")
    if not KEY_RE.match(api_key):
        raise ApiError(400, "INVALID_API_KEY")
    if secret is not None and not SECRET_RE.match(str(secret)):
        raise ApiError(400, "INVALID_WEBHOOK_SECRET")
    secrets_store.put(secrets_store.account_path(p.account_id, "pey", "api-key"), api_key)
    if secret:
        secrets_store.put(secrets_store.account_path(p.account_id, "pey", "webhook-secret"), str(secret))
    status = "READY" if secret or secrets_store.get(secrets_store.account_path(p.account_id, "pey", "webhook-secret")) else "KEY_ONLY"
    db.table().put_item(Item={"PK": db.acc_pk(p.account_id), "SK": "CREDENTIALS", "status": status,
                              "apiKeyLast4": api_key[-4:], "updatedAt": ids.iso(), "updatedBy": p.user_id})
    return response(200, {"status": status, "apiKeyLast4": api_key[-4:]})


def _get(event):
    p = auth.principal(event)
    p.require("credentials:write")
    item = db.get(db.acc_pk(p.account_id), "CREDENTIALS") or {}
    return response(200, {"status": item.get("status", "MISSING"), "apiKeyLast4": item.get("apiKeyLast4", "")})


ROUTES = {"PUT /api/credentials/pey": _put, "GET /api/credentials/pey": _get}


def handler(event, context=None):
    return dispatch(event, ROUTES)
