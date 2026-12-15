import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.update({
    "AWS_DEFAULT_REGION": "us-east-1",
    "AWS_REGION": "us-east-1",
    "AWS_ACCESS_KEY_ID": "testing",
    "AWS_SECRET_ACCESS_KEY": "testing",
    "TABLE_NAME": "TequioTable",
    "PEY_MODE": "mock",
    "DEMO_ACCOUNT_ID": "puesto-rosa-01",
})


@pytest.fixture()
def aws(monkeypatch):
    from moto import mock_aws

    from tequio import db, events, secrets_store

    monkeypatch.setenv("PEY_MODE", "mock")
    with mock_aws():
        db.reset_cache()
        secrets_store.reset_cache()
        events.recorded().clear()
        db.create_table()
        yield
    db.reset_cache()
    secrets_store.reset_cache()


@pytest.fixture()
def owner(aws):
    from tequio import accounts

    res = accounts.create_account(
        {"displayName": "Puesto de Rosa", "businessKeyword": "nopal", "loginHandle": "rosa", "pin": "123456",
         "entityType": "PERSON"},
        account_id="puesto-rosa-01",
    )
    return res


def api(handler_module, method, path, *, body=None, token=None, path_params=None, query=None, raw=None, headers=None,
        b64=False):
    import base64
    import json

    route = f"{method} {path}"
    h = dict(headers or {})
    if token:
        h["authorization"] = f"Bearer {token}"
    data = raw if raw is not None else (json.dumps(body) if body is not None else "")
    if b64:
        data = base64.b64encode(data.encode() if isinstance(data, str) else data).decode()
    event = {"routeKey": route, "headers": h, "body": data, "isBase64Encoded": b64,
             "pathParameters": path_params or {}, "queryStringParameters": query or {}}
    res = handler_module.handler(event, None)
    payload = json.loads(res["body"]) if res.get("body") else None
    return res["statusCode"], payload
