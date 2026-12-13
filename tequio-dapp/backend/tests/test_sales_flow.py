import json

import pytest

from handlers import auth as h_auth
from handlers import ledger as h_ledger
from handlers import sales as h_sales
from handlers import webhook_pey as h_wh
from tequio import accounts, db, events, ids, pey, relayer, reconcile, stdwh
from tests.conftest import api


def new_sale(token, amount=1, **extra):
    status, sale = api(h_sales, "POST", "/api/sales", token=token,
                       body={"amountCents": amount, "concept": "Tacos", "method": "CODI_QR", **extra})
    assert status == 201, sale
    return sale


def pey_webhook(account_id, sale, tx_id, amount_cents, *, b64=False, headers_override=None, raw_override=None):
    payload = pey.payment_payload(sale={**sale, "accountId": account_id}, transaction_id=tx_id, amount_cents=amount_cents,
                                  simulated=True)
    raw = raw_override or json.dumps(payload)
    secret = pey.webhook_secret_for(account_id)
    hdrs = headers_override or {k.title(): v for k, v in stdwh.signed_headers(secret, raw).items()}
    return api(h_wh, "POST", "/api/webhooks/pey/{accountId}", raw=raw, headers=hdrs,
               path_params={"accountId": account_id}, b64=b64)


def test_sale_always_has_valid_num_ref(owner):
    sale = new_sale(owner["sessionToken"])
    assert pey.NUM_REF_RE.match(sale["numRef"]) and sale["numRef"] != "0"
    assert sale["status"] == "PENDING" and sale["mode"] == "mock" and sale["simulated"] is True
    assert sale["qrString"].startswith("SIMULADO|")
    assert sale["onchain"]["chainId"] == 84532


def test_signed_webhook_marks_paid_and_reveals_otp(owner):
    sale = new_sale(owner["sessionToken"])
    status, res = pey_webhook("puesto-rosa-01", sale, "tx-1", 1, b64=True)
    assert status == 200 and res["result"] == "PAID"
    _, got = api(h_sales, "GET", "/api/sales/{saleId}", token=owner["sessionToken"], path_params={"saleId": sale["saleId"]})
    assert got["status"] == "PAID" and len(got["deliveryOtp"]) == 6 and got["qrString"] is None
    assert got["peyTransactionId"] == "tx-1"
    types = [e["type"] for e in events.recorded()]
    assert "sale.paid" in types and "ledger.updated" in types


def test_invalid_signature_is_rejected(owner):
    sale = new_sale(owner["sessionToken"])
    bad = stdwh.signed_headers(stdwh.new_secret(), "{}")
    status, res = pey_webhook("puesto-rosa-01", sale, "tx-x", 1, headers_override=bad)
    assert status == 401 and res["error"] == "INVALID_SIGNATURE"
    assert db.get("TX#tx-x", "TX") is None


def test_same_webhook_id_is_processed_once(owner):
    sale = new_sale(owner["sessionToken"])
    payload = json.dumps(pey.payment_payload(sale={**sale, "accountId": "puesto-rosa-01"}, transaction_id="tx-wh",
                                             amount_cents=1, simulated=True))
    hdrs = stdwh.signed_headers(pey.webhook_secret_for("puesto-rosa-01"), payload)
    first = pey_webhook("puesto-rosa-01", sale, "tx-wh", 1, raw_override=payload, headers_override=hdrs)
    second = pey_webhook("puesto-rosa-01", sale, "tx-wh", 1, raw_override=payload, headers_override=hdrs)
    assert first[1]["result"] == "PAID"
    assert second[1] == {"ok": True, "duplicate": True, "reason": "WEBHOOK_ID"}


def test_same_transaction_with_new_webhook_id_is_duplicate(owner):
    sale = new_sale(owner["sessionToken"])
    assert pey_webhook("puesto-rosa-01", sale, "tx-dup", 1)[1]["result"] == "PAID"
    assert pey_webhook("puesto-rosa-01", sale, "tx-dup", 1)[1]["result"] == "DUPLICATE"
    _, summary = api(h_ledger, "GET", "/api/ledger/summary", token=owner["sessionToken"])
    assert summary["codiTotalCents"] == 1 and summary["verifiedCodiCount"] == 1


def test_second_payment_on_same_qr_is_overpayment(owner):
    sale = new_sale(owner["sessionToken"])
    assert pey_webhook("puesto-rosa-01", sale, "tx-a", 1)[1]["result"] == "PAID"
    assert pey_webhook("puesto-rosa-01", sale, "tx-b", 1)[1]["result"] == "OVERPAYMENT"
    _, got = api(h_sales, "GET", "/api/sales/{saleId}", token=owner["sessionToken"], path_params={"saleId": sale["saleId"]})
    assert got["status"] == "PAID" and got["overpaymentCount"] == 1 and got["peyTransactionId"] == "tx-a"
    _, alerts = api(h_ledger, "GET", "/api/ledger/alerts", token=owner["sessionToken"])
    assert [a["reason"] for a in alerts] == ["OVERPAYMENT"]
    _, summary = api(h_ledger, "GET", "/api/ledger/summary", token=owner["sessionToken"])
    assert summary["codiTotalCents"] == 2  # el dinero sí llegó; la alerta pide devolverlo


def test_different_amount_is_mismatch_then_exact_payment_wins(owner):
    sale = new_sale(owner["sessionToken"], amount=5000)
    assert pey_webhook("puesto-rosa-01", sale, "tx-m1", 4000)[1]["result"] == "AMOUNT_MISMATCH"
    assert pey_webhook("puesto-rosa-01", sale, "tx-m2", 5000)[1]["result"] == "PAID"
    _, alerts = api(h_ledger, "GET", "/api/ledger/alerts", token=owner["sessionToken"])
    assert [a["reason"] for a in alerts] == ["AMOUNT_MISMATCH"]


def test_payment_after_expiration_is_paid_late(owner):
    sale = new_sale(owner["sessionToken"])
    item = db.get(db.acc_pk("puesto-rosa-01"), f"SALE#{sale['saleId']}")
    db.table().update_item(Key={"PK": item["PK"], "SK": item["SK"]}, UpdateExpression="SET expiresAt = :e",
                           ExpressionAttributeValues={":e": ids.now_ts() - 1000})
    assert reconcile.run_once()["expired"] == 1
    assert pey_webhook("puesto-rosa-01", sale, "tx-late", 1)[1]["result"] == "PAID_LATE"
    _, alerts = api(h_ledger, "GET", "/api/ledger/alerts", token=owner["sessionToken"])
    assert alerts[0]["reason"] == "PAID_LATE"


def test_demo_policy_caps_amount(aws):
    acc = accounts.create_account({"displayName": "Demo", "loginHandle": "jurado", "pin": "654321", "entityType": "PERSON"},
                                  account_id="demo-jurado", demo_max_cents=1)
    new_sale(acc["sessionToken"], amount=1)
    status, res = api(h_sales, "POST", "/api/sales", token=acc["sessionToken"],
                      body={"amountCents": 2, "concept": "x", "method": "CODI_QR"})
    assert status == 422 and res["error"] == "DEMO_AMOUNT_LIMIT"


def test_delivery_requires_correct_otp_and_locks(owner):
    tok = owner["sessionToken"]
    sale = new_sale(tok)
    pey_webhook("puesto-rosa-01", sale, "tx-d", 1)
    _, paid = api(h_sales, "GET", "/api/sales/{saleId}", token=tok, path_params={"saleId": sale["saleId"]})
    status, res = api(h_sales, "POST", "/api/sales/{saleId}/deliver", token=tok, path_params={"saleId": sale["saleId"]},
                      body={"otp": "000000" if paid["deliveryOtp"] != "000000" else "111111"})
    assert status == 400 and res["error"] == "INVALID_OTP"
    status, res = api(h_sales, "POST", "/api/sales/{saleId}/deliver", token=tok, path_params={"saleId": sale["saleId"]},
                      body={"otp": paid["deliveryOtp"]})
    assert status == 200 and res["status"] == "DELIVERED"


def test_deliver_unpaid_sale_fails(owner):
    sale = new_sale(owner["sessionToken"])
    status, res = api(h_sales, "POST", "/api/sales/{saleId}/deliver", token=owner["sessionToken"],
                      path_params={"saleId": sale["saleId"]}, body={"otp": "123456"})
    assert status == 409 and res["error"] == "SALE_NOT_PAID"


def test_cash_and_summary(owner):
    tok = owner["sessionToken"]
    api(h_ledger, "POST", "/api/ledger/cash", token=tok, body={"amountCents": 5000, "note": "Venta en efectivo", "type": "CASH_IN"})
    api(h_ledger, "POST", "/api/ledger/cash", token=tok, body={"amountCents": 1000, "note": "Hielo", "type": "CASH_OUT"})
    sale = new_sale(tok)
    pey_webhook("puesto-rosa-01", sale, "tx-s", 1)
    _, s = api(h_ledger, "GET", "/api/ledger/summary", token=tok)
    assert (s["cashInCents"], s["cashOutCents"], s["codiTotalCents"], s["netTotalCents"]) == (5000, 1000, 1, 4001)
    assert s["byChannel"]["POS"] == {"codiCents": 1, "count": 1}
    assert s["nivel2Bis"]["capDigitalUdis"] == 12000 and s["nivel2Bis"]["monthDigitalCents"] == 1
    assert len(s["recentItems"]) == 3


def test_simulated_payment_in_live_never_counts_as_real(owner, monkeypatch):
    tok = owner["sessionToken"]
    sale = new_sale(tok)  # creada en mock; se cambia a live para simular el escenario de demo con red caída
    item = db.get(db.acc_pk("puesto-rosa-01"), f"SALE#{sale['saleId']}")
    db.table().update_item(Key={"PK": item["PK"], "SK": item["SK"]}, UpdateExpression="SET #m = :l, simulated = :f",
                           ExpressionAttributeNames={"#m": "mode"}, ExpressionAttributeValues={":l": "live", ":f": False})
    monkeypatch.setenv("PEY_MODE", "live")
    monkeypatch.setenv("ALLOW_DEMO_SIMULATION", "true")
    status, res = api(h_wh, "POST", "/api/demo/simulate-payment", token=tok, body={"saleId": sale["saleId"]})
    assert status == 200 and res["sale"]["status"] == "PAID" and res["sale"]["simulated"] is True
    _, s = api(h_ledger, "GET", "/api/ledger/summary", token=tok)
    assert s["codiTotalCents"] == 0 and s["simulatedCents"] == 1


def test_simulation_disabled_in_live_by_default(owner, monkeypatch):
    sale = new_sale(owner["sessionToken"])
    monkeypatch.setenv("PEY_MODE", "live")
    status, res = api(h_wh, "POST", "/api/demo/simulate-payment", token=owner["sessionToken"], body={"saleId": sale["saleId"]})
    assert status == 403 and res["error"] == "SIMULATION_DISABLED"


def test_mock_simulate_with_duplicate(owner):
    sale = new_sale(owner["sessionToken"])
    status, res = api(h_wh, "POST", "/api/demo/simulate-payment", token=owner["sessionToken"],
                      body={"saleId": sale["saleId"], "duplicate": True})
    assert status == 200
    assert res["results"][0]["result"] == "PAID" and res["results"][1]["duplicate"] is True


def test_roles_and_tenant_isolation(owner):
    tok = owner["sessionToken"]
    _, pair = api(h_auth, "POST", "/api/auth/pair/start", token=tok, body={"role": "AUDITOR"})
    _, aud = api(h_auth, "POST", "/api/auth/pair/complete", body={"pairCode": pair["pairCode"], "deviceName": "Tablet"})
    status, res = api(h_sales, "POST", "/api/sales", token=aud["sessionToken"],
                      body={"amountCents": 1, "concept": "x", "method": "CODI_QR"})
    assert status == 403
    other = accounts.create_account({"displayName": "Otro", "loginHandle": "otro", "pin": "222222", "entityType": "PERSON"},
                                    account_id="otro-puesto")
    sale = new_sale(tok)
    status, _ = api(h_sales, "GET", "/api/sales/{saleId}", token=other["sessionToken"], path_params={"saleId": sale["saleId"]})
    assert status == 404
    status, res = api(h_sales, "POST", "/api/sales", token=other["sessionToken"],
                      body={"merchantId": "puesto-rosa-01", "amountCents": 1, "concept": "x", "method": "CODI_QR"})
    assert status == 403
    # Un webhook firmado para otra cuenta no puede tocar ventas ajenas.
    assert pey_webhook("otro-puesto", sale, "tx-cross", 1)[1]["ignored"] == "UNKNOWN_SALE"


def test_auditor_never_sees_delivery_otp(owner):
    tok = owner["sessionToken"]
    sale = new_sale(tok)
    pey_webhook("puesto-rosa-01", sale, "tx-aud", 1)
    _, pair = api(h_auth, "POST", "/api/auth/pair/start", token=tok, body={"role": "AUDITOR"})
    _, aud = api(h_auth, "POST", "/api/auth/pair/complete", body={"pairCode": pair["pairCode"]})
    _, got = api(h_sales, "GET", "/api/sales/{saleId}", token=aud["sessionToken"], path_params={"saleId": sale["saleId"]})
    assert got["status"] == "PAID" and got["deliveryOtp"] is None


def test_login_lockout_and_ws_ticket_single_use(owner):
    from handlers import ws

    for _ in range(5):
        assert api(h_auth, "POST", "/api/auth/login", body={"loginHandle": "rosa", "pin": "999999"})[0] == 401
    assert api(h_auth, "POST", "/api/auth/login", body={"loginHandle": "rosa", "pin": "123456"})[0] == 423
    _, t = api(h_auth, "POST", "/api/auth/ws-ticket", token=owner["sessionToken"])
    ok = ws.handler({"requestContext": {"routeKey": "$connect", "connectionId": "c1"}, "queryStringParameters": {"ticket": t["ticket"]}})
    again = ws.handler({"requestContext": {"routeKey": "$connect", "connectionId": "c2"}, "queryStringParameters": {"ticket": t["ticket"]}})
    assert ok["statusCode"] == 200 and again["statusCode"] == 401


def test_relayer_mock_marks_simulated_and_never_blocks_payment(owner):
    tok = owner["sessionToken"]
    sale = new_sale(tok)
    pey_webhook("puesto-rosa-01", sale, "tx-r", 1)
    assert relayer.run_once() == {"SKIPPED_SIMULATED": 1}
    _, got = api(h_sales, "GET", "/api/sales/{saleId}", token=tok, path_params={"saleId": sale["saleId"]})
    assert got["onchain"]["status"] == "SKIPPED_SIMULATED" and got["onchain"]["saleHash"].startswith("0x")
    assert got["status"] == "PAID"


def test_relayer_live_without_rpc_retries_and_keeps_sale_paid(owner, monkeypatch):
    tok = owner["sessionToken"]
    sale = new_sale(tok)
    pey_webhook("puesto-rosa-01", sale, "tx-rpc", 1)
    monkeypatch.setenv("RELAYER_MODE", "live")
    monkeypatch.setenv("ANCHOR_SIMULATED", "true")
    monkeypatch.setenv("TEQUIO_REGISTRY_ADDRESS", "0x" + "11" * 20)
    monkeypatch.setenv("BASE_SEPOLIA_RPC_URL", "http://127.0.0.1:9")
    from tequio import secrets_store

    secrets_store.put(secrets_store.path("app", "relayer-private-key"), "0x" + "22" * 32)
    assert relayer.run_once() == {"RETRY": 1}
    _, got = api(h_sales, "GET", "/api/sales/{saleId}", token=tok, path_params={"saleId": sale["saleId"]})
    assert got["status"] == "PAID" and got["onchain"]["status"] == "PENDING_RELAY"


def test_calldata_encoding_matches_abi():
    data = relayer.encode_call(relayer.SIG_DELIVERY, "0x" + "aa" * 32, "0x" + "bb" * 32)
    assert data.startswith("0x" + relayer.selector(relayer.SIG_DELIVERY).hex())
    assert len(data) == 2 + 8 + 64 * 2


@pytest.mark.parametrize("amount", [0, -1, 1.5, "1", True, 10**9])
def test_invalid_amounts(owner, amount):
    status, res = api(h_sales, "POST", "/api/sales", token=owner["sessionToken"],
                      body={"amountCents": amount, "concept": "x", "method": "CODI_QR"})
    assert status == 400 and res["error"] == "INVALID_AMOUNT"
