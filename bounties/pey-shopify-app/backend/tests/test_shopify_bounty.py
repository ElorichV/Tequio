"""Suite pytest + moto para el Bounty Shopify App."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import sys
import time
from pathlib import Path

import pytest
from moto import mock_aws

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from handlers import charges, compliance, oauth, orders_webhook, pey_webhook, tickets  # noqa: E402
from services import crypto, db  # noqa: E402

SHOPIFY_KEY = "shp_client_test"
SHOPIFY_SECRET = "shp_secret_test_1234567890"


def _ev(route_key: str, method: str, path: str, body: dict | str | None = None, headers: dict | None = None, qs: dict | None = None, path_params: dict | None = None):
    raw = body if isinstance(body, str) else (json.dumps(body) if body is not None else "")
    return {
        "version": "2.0",
        "routeKey": route_key,
        "rawPath": path,
        "headers": headers or {},
        "queryStringParameters": qs or {},
        "pathParameters": path_params or {},
        "body": raw,
        "isBase64Encoded": False,
        "requestContext": {"http": {"method": method, "path": path}},
    }


def _sign_shopify_webhook(raw: str) -> str:
    digest = hmac.new(SHOPIFY_SECRET.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).digest()
    return base64.b64encode(digest).decode("ascii")


def _sign_oauth_qs(params: dict[str, str]) -> dict[str, str]:
    pairs = [f"{k}={params[k]}" for k in sorted(params.keys())]
    sig = hmac.new(SHOPIFY_SECRET.encode("utf-8"), "&".join(pairs).encode("utf-8"), hashlib.sha256).hexdigest()
    return {**params, "hmac": sig}


def _make_jwt(shop_domain: str) -> str:
    def b64u(obj: dict) -> str:
        raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    now = int(time.time())
    hdr = b64u({"alg": "HS256", "typ": "JWT"})
    pl = b64u({"aud": SHOPIFY_KEY, "dest": f"https://{shop_domain}", "nbf": now - 10, "exp": now + 120})
    sig = hmac.new(SHOPIFY_SECRET.encode("utf-8"), f"{hdr}.{pl}".encode("ascii"), hashlib.sha256).digest()
    return f"{hdr}.{pl}.{base64.urlsafe_b64encode(sig).decode('ascii').rstrip('=')}"


@pytest.fixture()
def aws_env(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("TABLE_NAME", "PeyShopifyBountyTable")
    monkeypatch.setenv("PEY_MODE", "mock")
    monkeypatch.setenv("SHOPIFY_MODE", "mock")
    monkeypatch.setenv("SHOPIFY_API_KEY", SHOPIFY_KEY)
    monkeypatch.setenv("SHOPIFY_API_SECRET", SHOPIFY_SECRET)
    with mock_aws():
        db.create_table_for_tests("PeyShopifyBountyTable")
        yield


def test_oauth_config_order_webhook_pey_and_compliance(aws_env):
    shop = "tienda-rosa.myshopify.com"
    wh_secret = "whsec_" + base64.b64encode(b"abcdef0123456789abcdef0123456789").decode("ascii")

    # 1. OAuth callback con HMAC invalido -> 401
    bad_oauth = oauth.handler(_ev("GET /api/shopify/auth/callback", "GET", "/api/shopify/auth/callback", qs={"shop": shop, "code": "abc", "hmac": "bad"}), None)
    assert bad_oauth["statusCode"] == 401

    # 2. OAuth callback valido -> 200
    qs = _sign_oauth_qs({"code": "auth_123", "shop": shop, "timestamp": str(int(time.time()))})
    ok_oauth = oauth.handler(_ev("GET /api/shopify/auth/callback", "GET", "/api/shopify/auth/callback", qs=qs), None)
    assert ok_oauth["statusCode"] == 200

    # 3. Guardar configuracion via Embedded Admin JWT
    jwt_tok = _make_jwt(shop)
    cfg_res = charges.handler(
        _ev(
            "POST /api/shopify/v1/admin/config",
            "POST",
            "/api/shopify/v1/admin/config",
            {"bankAccountId": "ba_01TEST", "peyApiKey": "pk_test", "peyWebhookSecret": wh_secret},
            headers={"authorization": f"Bearer {jwt_tok}"},
        ),
        None,
    )
    assert cfg_res["statusCode"] == 200

    # 4. Webhook orders/create con metodo CoDi -> crea cargo PENDING
    order_raw = json.dumps({
        "id": 9001,
        "name": "#1001",
        "admin_graphql_api_id": "gid://shopify/Order/9001",
        "total_price": "0.01",
        "gateway": "CoDi (Transferencia instantanea)",
    })
    ord_res = orders_webhook.handler(
        _ev(
            "POST /api/shopify/webhooks/orders-create",
            "POST",
            "/api/shopify/webhooks/orders-create",
            order_raw,
            headers={"x-shopify-shop-domain": shop, "x-shopify-hmac-sha256": _sign_shopify_webhook(order_raw)},
        ),
        None,
    )
    assert ord_res["statusCode"] == 201
    chg = json.loads(ord_res["body"])
    assert chg["status"] == "PENDING"

    # 5. Webhook pey valido -> PAID + orderMarkAsPaid
    ts = int(time.time())
    pey_raw = json.dumps({"event": "codi.qr.payment_received", "data": {"codiQrId": chg["codiQrId"], "transactionId": "tx_shp_1", "trackingKey": "SPEI100"}})
    std_hdrs = crypto.sign_standard_webhook(wh_secret, "msg_shp_1", ts, pey_raw)
    paid_res = pey_webhook.handler(
        _ev("POST /api/webhooks/pey/{shopDomain}", "POST", f"/api/webhooks/pey/{shop}", pey_raw, headers=std_hdrs, path_params={"shopDomain": shop}),
        None,
    )
    assert paid_res["statusCode"] == 200
    assert json.loads(paid_res["body"])["status"] == "PAID"

    # 6. Doble pago sobre el mismo QR -> OVERPAID
    pey_raw2 = json.dumps({"event": "codi.qr.payment_received", "data": {"codiQrId": chg["codiQrId"], "transactionId": "tx_shp_2", "trackingKey": "SPEI101"}})
    std_hdrs2 = crypto.sign_standard_webhook(wh_secret, "msg_shp_2", ts, pey_raw2)
    over_res = pey_webhook.handler(
        _ev("POST /api/webhooks/pey/{shopDomain}", "POST", f"/api/webhooks/pey/{shop}", pey_raw2, headers=std_hdrs2, path_params={"shopDomain": shop}),
        None,
    )
    assert over_res["statusCode"] == 200
    assert json.loads(over_res["body"])["status"] == "OVERPAID"

    # 7. Compliance webhook HMAC invalido -> 401 obligatorio
    comp_raw = json.dumps({"shop_domain": shop})
    bad_comp = compliance.handler(
        _ev("POST /api/shopify/webhooks/compliance", "POST", "/api/shopify/webhooks/compliance", comp_raw, headers={"x-shopify-topic": "shop/redact", "x-shopify-hmac-sha256": "invalid"}),
        None,
    )
    assert bad_comp["statusCode"] == 401

    # 8. Compliance shop/redact valido -> 200 y purga configuracion
    ok_comp = compliance.handler(
        _ev("POST /api/shopify/webhooks/compliance", "POST", "/api/shopify/webhooks/compliance", comp_raw, headers={"x-shopify-topic": "shop/redact", "x-shopify-shop-domain": shop, "x-shopify-hmac-sha256": _sign_shopify_webhook(comp_raw)}),
        None,
    )
    assert ok_comp["statusCode"] == 200
    assert db.get_shop(shop) is None


def test_shopify_flat_official_pey_webhook_payload(aws_env):
    shop = "tienda-flat.myshopify.com"
    wh_secret = "whsec_" + base64.b64encode(b"11223344556677881122334455667788").decode("ascii")
    ts = int(time.time())
    qs = _sign_oauth_qs({"code": "auth_flat", "shop": shop, "timestamp": str(ts)})
    assert oauth.handler(_ev("GET /api/shopify/auth/callback", "GET", "/api/shopify/auth/callback", qs=qs), None)["statusCode"] == 200

    cfg_res = charges.handler(
        _ev(
            "POST /api/shopify/v1/admin/config",
            "POST",
            "/api/shopify/v1/admin/config",
            {"bankAccountId": "ba_02TEST", "peyApiKey": "pk_test", "peyWebhookSecret": wh_secret},
            headers={"authorization": f"Bearer {_make_jwt(shop)}"},
        ),
        None,
    )
    assert cfg_res["statusCode"] == 200

    order_raw = json.dumps({"id": 9002, "name": "#1002", "admin_graphql_api_id": "gid://shopify/Order/9002", "total_price": "0.01", "gateway": "CoDi"})
    chg = json.loads(
        orders_webhook.handler(
            _ev("POST /api/shopify/webhooks/orders-create", "POST", "/api/shopify/webhooks/orders-create", order_raw, headers={"x-shopify-shop-domain": shop, "x-shopify-hmac-sha256": _sign_shopify_webhook(order_raw)}),
            None,
        )["body"]
    )

    flat_pey = json.dumps({
        "type": "codi.qr.payment_received",
        "codiQrId": chg["codiQrId"],
        "transactionId": "tx_flat_shp_1",
        "amount": 0.01,
        "numRef": chg["numRef"],
        "metadata": {"trackingKey": "SPEI_FLAT_SHP", "clabe": "012180000000008888", "customerEmail": "no-guardar@example.com"},
    })
    std_hdrs = crypto.sign_standard_webhook(wh_secret, "msg_flat_shp_1", ts, flat_pey)
    paid_res = pey_webhook.handler(
        _ev("POST /api/webhooks/pey/{shopDomain}", "POST", f"/api/webhooks/pey/{shop}", flat_pey, headers=std_hdrs, path_params={"shopDomain": shop}),
        None,
    )
    assert paid_res["statusCode"] == 200
    assert json.loads(paid_res["body"])["status"] == "PAID"
    stored = db.get_charge(chg["chargeId"])
    assert stored["trackingKey"] == "SPEI_FLAT_SHP"
    # LFPDPPP: la CLABE completa y email del pagador NO deben persistirse en DynamoDB
    raw_ddb = json.dumps(db.table().scan()["Items"], default=str)
    assert "012180000000008888" not in raw_ddb
    assert "no-guardar@example.com" not in raw_ddb

    # Firma invalida con JSON corrupto debe rechazarse con 401 ANTES de intentar parsear JSON
    corrupt_res = pey_webhook.handler(
        _ev(
            "POST /api/webhooks/pey/{shopDomain}",
            "POST",
            f"/api/webhooks/pey/{shop}",
            "{not-valid-json",
            headers={"webhook-id": "msg_bad", "webhook-timestamp": str(ts), "webhook-signature": "v1,bad"},
            path_params={"shopDomain": shop},
        ),
        None,
    )
    assert corrupt_res["statusCode"] == 401


def test_shopify_ticket_cfdi_and_factura_global(aws_env):
    shop = "cfdi-shop.myshopify.com"
    wh_secret = "whsec_" + base64.b64encode(b"99887766554433229988776655443322").decode("ascii")
    ts = int(time.time())
    qs = _sign_oauth_qs({"code": "auth_cfdi", "shop": shop, "timestamp": str(ts)})
    assert oauth.handler(_ev("GET /api/shopify/auth/callback", "GET", "/api/shopify/auth/callback", qs=qs), None)["statusCode"] == 200
    charges.handler(
        _ev("POST /api/shopify/v1/admin/config", "POST", "/api/shopify/v1/admin/config",
            {"bankAccountId": "ba_04TEST", "peyApiKey": "pk_test", "peyWebhookSecret": wh_secret},
            headers={"authorization": f"Bearer {_make_jwt(shop)}"}),
        None,
    )
    order_raw = json.dumps({"id": 9003, "name": "#1003", "admin_graphql_api_id": "gid://shopify/Order/9003", "total_price": "35.00", "gateway": "CoDi"})
    chg = json.loads(
        orders_webhook.handler(
            _ev("POST /api/shopify/webhooks/orders-create", "POST", "/api/shopify/webhooks/orders-create", order_raw,
                headers={"x-shopify-shop-domain": shop, "x-shopify-hmac-sha256": _sign_shopify_webhook(order_raw)}),
            None,
        )["body"]
    )
    pey_raw = json.dumps({"type": "codi.qr.payment_received", "codiQrId": chg["codiQrId"], "transactionId": "tx_shp_cfdi_1", "amount": 35.0})
    std_hdrs = crypto.sign_standard_webhook(wh_secret, "msg_shp_cfdi_1", ts, pey_raw)
    paid_res = json.loads(
        pey_webhook.handler(_ev("POST /api/webhooks/pey/{shopDomain}", "POST", f"/api/webhooks/pey/{shop}", pey_raw, headers=std_hdrs, path_params={"shopDomain": shop}), None)["body"]
    )
    folio = paid_res["ticketFolio"]
    token = paid_res["ticketUrl"].split("token=", 1)[-1]
    assert folio.startswith("TQ-")

    fg1 = json.loads(tickets.handler(_ev("GET /api/reports/factura-global", "GET", "/api/reports/factura-global", qs={"shopDomain": shop}), None)["body"])
    assert fg1["total_tickets"] == 1
    assert fg1["total_mxn"] == "35.00"

    cfdi_res = tickets.handler(
        _ev("POST /api/tickets/{ticketFolio}/cfdi-request", "POST", f"/api/tickets/{folio}/cfdi-request",
            {"rfc_receptor": "XAXX010101000", "nombre_razon_social": "cliente shopify", "cp_domicilio_fiscal": "06600", "regimen_fiscal_receptor": "616", "uso_cfdi": "G03"},
            path_params={"ticketFolio": folio}, qs={"token": token}),
        None,
    )
    assert cfdi_res["statusCode"] == 200
    assert json.loads(cfdi_res["body"])["fiscal_status"] == "CFDI_SOLICITADO"

    fg2 = json.loads(tickets.handler(_ev("GET /api/reports/factura-global", "GET", "/api/reports/factura-global", qs={"shopDomain": shop}), None)["body"])
    assert fg2["total_tickets"] == 0
