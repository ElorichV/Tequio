"""Suite pytest + moto para el Bounty WordPress / WooCommerce."""
from __future__ import annotations

import base64
import json
import os
import sys
import time
from pathlib import Path

import pytest
from moto import mock_aws

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from handlers import admin, charges, sites, tickets, webhooks  # noqa: E402
from services import crypto, db  # noqa: E402


def _ev(route_key: str, method: str, path: str, body: dict | str | None = None, headers: dict | None = None, path_params: dict | None = None, query: dict | None = None):
    raw = body if isinstance(body, str) else (json.dumps(body) if body is not None else "")
    return {
        "version": "2.0",
        "routeKey": route_key,
        "rawPath": path,
        "headers": headers or {},
        "pathParameters": path_params or {},
        "queryStringParameters": query or {},
        "body": raw,
        "isBase64Encoded": False,
        "requestContext": {"http": {"method": method, "path": path}},
    }


@pytest.fixture()
def aws_env(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("TABLE_NAME", "PeyWpBountyTable")
    monkeypatch.setenv("PEY_MODE", "mock")
    with mock_aws():
        db.create_table_for_tests("PeyWpBountyTable")
        yield


def test_full_wp_charge_webhook_idempotency_and_overpayment(aws_env):
    wh_secret = "whsec_" + base64.b64encode(b"0123456789abcdef0123456789abcdef").decode("ascii")
    res_site = sites.handler(
        _ev(
            "POST /wp/v1/sites",
            "POST",
            "/wp/v1/sites",
            {
                "siteId": "tienda-rosa",
                "siteUrl": "mock://tienda.example",
                "wpWebhookUrl": "mock://tienda.example/wp-json/pey-codi/v1/webhook",
                "bankAccountId": "ba_01TEST",
                "peyApiKey": "pk_test",
                "peyWebhookSecret": wh_secret,
            },
        ),
        None,
    )
    assert res_site["statusCode"] == 201
    site_data = json.loads(res_site["body"])
    wp_secret = site_data["wpSecret"]

    # 1. Peticion sin firma debe fallar 401
    bad_chg = charges.handler(_ev("POST /wp/v1/charges", "POST", "/wp/v1/charges", {"orderId": "101", "amountCents": 1}), None)
    assert bad_chg["statusCode"] == 401

    # 2. Crear cargo QR valido con firma HMAC-SHA256
    payload_str = json.dumps({"orderId": "101", "orderKey": "wc_order_abc", "amountCents": 1, "mode": "qr"})
    ts = int(time.time())
    sig = crypto.sign_wp_payload(wp_secret, ts, payload_str)
    ok_chg = charges.handler(
        _ev(
            "POST /wp/v1/charges",
            "POST",
            "/wp/v1/charges",
            payload_str,
            headers={"x-wp-site-id": "tienda-rosa", "x-wp-timestamp": str(ts), "x-wp-signature": sig},
        ),
        None,
    )
    assert ok_chg["statusCode"] == 201
    chg = json.loads(ok_chg["body"])
    assert chg["status"] == "PENDING"
    assert len(chg["numRef"]) == 7

    # 3. Webhook pey con firma invalida -> 401
    wh_body = json.dumps({"event": "codi.qr.payment_received", "data": {"codiQrId": chg["codiQrId"], "transactionId": "tx_1", "trackingKey": "SPEI001"}})
    bad_wh = webhooks.handler(
        _ev("POST /webhooks/pey/{siteId}", "POST", "/webhooks/pey/tienda-rosa", wh_body, headers={"webhook-id": "msg_1", "webhook-timestamp": str(ts), "webhook-signature": "v1,invalid"}, path_params={"siteId": "tienda-rosa"}),
        None,
    )
    assert bad_wh["statusCode"] == 401

    # 4. Webhook pey valido -> PAID
    std_hdrs = crypto.sign_standard_webhook(wh_secret, "msg_1", ts, wh_body)
    ok_wh = webhooks.handler(
        _ev("POST /webhooks/pey/{siteId}", "POST", "/webhooks/pey/tienda-rosa", wh_body, headers=std_hdrs, path_params={"siteId": "tienda-rosa"}),
        None,
    )
    assert ok_wh["statusCode"] == 200
    assert json.loads(ok_wh["body"])["status"] == "PAID"

    # 5. Mismo webhook-id repetido -> idempotente (duplicate: true)
    dup_wh = webhooks.handler(
        _ev("POST /webhooks/pey/{siteId}", "POST", "/webhooks/pey/tienda-rosa", wh_body, headers=std_hdrs, path_params={"siteId": "tienda-rosa"}),
        None,
    )
    assert dup_wh["statusCode"] == 200
    assert json.loads(dup_wh["body"])["duplicate"] is True

    # 6. Segundo pago distinto sobre el mismo QR -> OVERPAID
    wh2_body = json.dumps({"event": "codi.qr.payment_received", "data": {"codiQrId": chg["codiQrId"], "transactionId": "tx_2", "trackingKey": "SPEI002"}})
    std_hdrs2 = crypto.sign_standard_webhook(wh_secret, "msg_2", ts, wh2_body)
    over_wh = webhooks.handler(
        _ev("POST /webhooks/pey/{siteId}", "POST", "/webhooks/pey/tienda-rosa", wh2_body, headers=std_hdrs2, path_params={"siteId": "tienda-rosa"}),
        None,
    )
    assert over_wh["statusCode"] == 200
    assert json.loads(over_wh["body"])["status"] == "OVERPAID"

    # 7. Metricas reflejan 1 cargo pagado
    met = admin.handler(_ev("GET /wp/v1/sites/{siteId}/metrics", "GET", "/wp/v1/sites/tienda-rosa/metrics", path_params={"siteId": "tienda-rosa"}), None)
    assert met["statusCode"] == 200
    assert json.loads(met["body"])["paidCharges"] == 1


def test_wp_flat_official_pey_webhook_payload(aws_env):
    wh_secret = "whsec_" + base64.b64encode(b"fedcba9876543210fedcba9876543210").decode("ascii")
    res_site = sites.handler(
        _ev(
            "POST /wp/v1/sites",
            "POST",
            "/wp/v1/sites",
            {
                "siteId": "tienda-flat",
                "siteUrl": "mock://flat.example",
                "wpWebhookUrl": "mock://flat.example/wp-json/pey-codi/v1/webhook",
                "bankAccountId": "ba_02TEST",
                "peyWebhookSecret": wh_secret,
            },
        ),
        None,
    )
    wp_secret = json.loads(res_site["body"])["wpSecret"]
    ts = int(time.time())
    payload_str = json.dumps({"orderId": "202", "amountCents": 1, "mode": "qr"})
    sig = crypto.sign_wp_payload(wp_secret, ts, payload_str)
    chg = json.loads(
        charges.handler(
            _ev(
                "POST /wp/v1/charges",
                "POST",
                "/wp/v1/charges",
                payload_str,
                headers={"x-wp-site-id": "tienda-flat", "x-wp-timestamp": str(ts), "x-wp-signature": sig},
            ),
            None,
        )["body"]
    )

    flat_wh = json.dumps({
        "type": "codi.qr.payment_received",
        "codiQrId": chg["codiQrId"],
        "transactionId": "tx_flat_wp_1",
        "amount": 0.01,
        "numRef": chg["numRef"],
        "metadata": {"trackingKey": "SPEI_FLAT_WP", "clabe": "012180000000009999", "customerEmail": "no-guardar@example.com"},
    })
    std_hdrs = crypto.sign_standard_webhook(wh_secret, "msg_flat_wp_1", ts, flat_wh)
    res_wh = webhooks.handler(
        _ev("POST /webhooks/pey/{siteId}", "POST", "/webhooks/pey/tienda-flat", flat_wh, headers=std_hdrs, path_params={"siteId": "tienda-flat"}),
        None,
    )
    assert res_wh["statusCode"] == 200
    assert json.loads(res_wh["body"])["status"] == "PAID"
    stored = db.get_charge(chg["chargeId"])
    assert stored["trackingKey"] == "SPEI_FLAT_WP"
    # LFPDPPP: la CLABE completa y email del pagador NO deben persistirse en DynamoDB
    raw_ddb = json.dumps(db.table().scan()["Items"], default=str)
    assert "012180000000009999" not in raw_ddb
    assert "no-guardar@example.com" not in raw_ddb

    # Firma invalida con JSON corrupto debe rechazarse con 401 ANTES de intentar parsear JSON
    corrupt_res = webhooks.handler(
        _ev(
            "POST /webhooks/pey/{siteId}",
            "POST",
            "/webhooks/pey/tienda-flat",
            "{not-valid-json",
            headers={"webhook-id": "msg_bad", "webhook-timestamp": str(ts), "webhook-signature": "v1,bad"},
            path_params={"siteId": "tienda-flat"},
        ),
        None,
    )
    assert corrupt_res["statusCode"] == 401


def test_wp_ticket_cfdi_and_factura_global(aws_env):
    wh_secret = "whsec_" + base64.b64encode(b"11223344556677881122334455667788").decode("ascii")
    res_site = sites.handler(
        _ev(
            "POST /wp/v1/sites",
            "POST",
            "/wp/v1/sites",
            {
                "siteId": "wp-cfdi",
                "siteUrl": "mock://wp-cfdi.example",
                "wpWebhookUrl": "mock://wp-cfdi.example/wp-json/pey-codi/v1/webhook",
                "bankAccountId": "ba_03TEST",
                "peyWebhookSecret": wh_secret,
            },
        ),
        None,
    )
    wp_secret = json.loads(res_site["body"])["wpSecret"]
    ts = int(time.time())
    payload_str = json.dumps({"orderId": "301", "amountCents": 2500, "mode": "qr"})
    sig = crypto.sign_wp_payload(wp_secret, ts, payload_str)
    chg = json.loads(
        charges.handler(
            _ev("POST /wp/v1/charges", "POST", "/wp/v1/charges", payload_str,
                headers={"x-wp-site-id": "wp-cfdi", "x-wp-timestamp": str(ts), "x-wp-signature": sig}),
            None,
        )["body"]
    )
    wh_body = json.dumps({"type": "codi.qr.payment_received", "codiQrId": chg["codiQrId"], "transactionId": "tx_wp_cfdi_1", "amount": 25.0})
    std_hdrs = crypto.sign_standard_webhook(wh_secret, "msg_wp_cfdi_1", ts, wh_body)
    wh_res = json.loads(webhooks.handler(_ev("POST /webhooks/pey/{siteId}", "POST", "/webhooks/pey/wp-cfdi", wh_body, headers=std_hdrs, path_params={"siteId": "wp-cfdi"}), None)["body"])
    folio = wh_res["ticketFolio"]
    token = wh_res["ticketUrl"].split("token=", 1)[-1]
    assert folio.startswith("TQ-")

    fg1 = json.loads(tickets.handler(_ev("GET /reports/factura-global", "GET", "/reports/factura-global", query={"siteId": "wp-cfdi"}), None)["body"])
    assert fg1["total_tickets"] == 1
    assert fg1["total_mxn"] == "25.00"

    cfdi_res = tickets.handler(
        _ev("POST /tickets/{ticketFolio}/cfdi-request", "POST", f"/tickets/{folio}/cfdi-request",
            {"rfc_receptor": "XAXX010101000", "nombre_razon_social": "cliente wp", "cp_domicilio_fiscal": "06600", "regimen_fiscal_receptor": "616", "uso_cfdi": "G03"},
            path_params={"ticketFolio": folio}, query={"token": token}),
        None,
    )
    assert cfdi_res["statusCode"] == 200
    assert json.loads(cfdi_res["body"])["fiscal_status"] == "CFDI_SOLICITADO"

    fg2 = json.loads(tickets.handler(_ev("GET /reports/factura-global", "GET", "/reports/factura-global", query={"siteId": "wp-cfdi"}), None)["body"])
    assert fg2["total_tickets"] == 0
