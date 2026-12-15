"""Las respuestas del backend cumplen los JSON Schemas de packages/shared (contrato con los frontends)."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from handlers import ledger as h_ledger
from handlers import sales as h_sales
from handlers import webhook_pey as h_wh
from tequio import events
from tests.conftest import api

SCHEMAS = Path(__file__).resolve().parents[2] / "packages" / "shared" / "schemas"


def check(name, data):
    schema = json.loads((SCHEMAS / name).read_text())
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=str)
    assert not errors, [e.message for e in errors]


def test_backend_payloads_match_shared_schemas(owner):
    tok = owner["sessionToken"]
    _, sale = api(h_sales, "POST", "/api/sales", token=tok, body={"amountCents": 1, "concept": "Agua", "method": "CODI_QR"})
    check("sale.schema.json", sale)
    api(h_wh, "POST", "/api/demo/simulate-payment", token=tok, body={"saleId": sale["saleId"]})
    api(h_wh, "POST", "/api/demo/simulate-payment", token=tok, body={"saleId": sale["saleId"]})
    _, paid = api(h_sales, "GET", "/api/sales/{saleId}", token=tok, path_params={"saleId": sale["saleId"]})
    check("sale.schema.json", paid)
    api(h_ledger, "POST", "/api/ledger/cash", token=tok, body={"amountCents": 100, "note": "x", "type": "CASH_IN"})
    _, summary = api(h_ledger, "GET", "/api/ledger/summary", token=tok)
    check("ledger-summary.schema.json", summary)
    _, alerts = api(h_ledger, "GET", "/api/ledger/alerts", token=tok)
    for a in alerts:
        check("overpayment-alert.schema.json", a)
    for env in events.recorded():
        check("ws-envelope.schema.json", env)
