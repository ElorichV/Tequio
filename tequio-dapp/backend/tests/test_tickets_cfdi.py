"""Pruebas de Ticket Digital de Compra, Autofacturacion CFDI 4.0 y Factura Global."""
from __future__ import annotations

import json

from handlers import sales, tickets, webhook_pey
from tequio import accounts, secrets_store, stdwh


def _ev(method: str, path: str, body: dict | str | None = None, token: str | None = None,
        path_params: dict | None = None, query: dict | None = None, headers: dict | None = None):
    hdrs = dict(headers or {})
    if token:
        hdrs["authorization"] = f"Bearer {token}"
    raw = body if isinstance(body, str) else (json.dumps(body) if body is not None else "")
    return {
        "version": "2.0",
        "routeKey": f"{method} {path}",
        "rawPath": path,
        "headers": hdrs,
        "pathParameters": path_params or {},
        "queryStringParameters": query or {},
        "body": raw,
        "isBase64Encoded": False,
        "requestContext": {"http": {"method": method, "path": path}},
    }


def test_ticket_digital_cfdi_request_and_factura_global(aws):
    acc = accounts.create_account(
        {"displayName": "Cafe Tequio", "businessKeyword": "cafe", "loginHandle": "cafe_tkt", "pin": "123456", "entityType": "PERSON"}
    )
    acc_id = acc["accountId"]
    tok = acc["sessionToken"]
    wh_secret = stdwh.new_secret()
    secrets_store.put(secrets_store.account_path(acc_id, "pey", "webhook-secret"), wh_secret)

    # 1. Crear dos ventas (una pedira factura, otra queda PUBLICO_EN_GENERAL)
    s1 = json.loads(sales.handler(_ev("POST", "/api/sales", {"amountCents": 15000, "concept": "Cafe y pan"}, token=tok), None)["body"])
    s2 = json.loads(sales.handler(_ev("POST", "/api/sales", {"amountCents": 5000, "concept": "Espresso"}, token=tok), None)["body"])

    # 2. Pagar ambas via webhook firmado sobre raw body
    for idx, s in enumerate((s1, s2), start=1):
        payload = json.dumps({
            "type": "codi.qr.payment_received",
            "codiQrId": s["codiQrId"],
            "transactionId": f"tx_tkt_{idx}",
            "amount": float(s["amountMxn"]),
            "metadata": {"trackingKey": f"TRK000{idx}"},
        })
        wh_hdrs = stdwh.signed_headers(wh_secret, payload, msg_id=f"msg_tkt_{idx}")
        res_wh = webhook_pey.handler(_ev("POST", "/api/webhooks/pey/{accountId}", payload, path_params={"accountId": acc_id}, headers=wh_hdrs), None)
        assert res_wh["statusCode"] == 200

    # 3. Verificar ticket generado en sale 1
    s1_paid = json.loads(sales.handler(_ev("GET", "/api/sales/{saleId}", token=tok, path_params={"saleId": s1["saleId"]}), None)["body"])
    folio1 = s1_paid["ticketFolio"]
    tkt_token1 = s1_paid["ticketToken"]
    assert folio1.startswith("TQ-")
    assert s1_paid["fiscalStatus"] == "PUBLICO_EN_GENERAL"

    # Token invalido -> 403
    bad_tkt = tickets.handler(_ev("GET", "/api/tickets/{ticketFolio}", path_params={"ticketFolio": folio1}, query={"token": "wrong"}), None)
    assert bad_tkt["statusCode"] == 403

    # GET JSON y HTML
    ok_json = tickets.handler(_ev("GET", "/api/tickets/{ticketFolio}", path_params={"ticketFolio": folio1}, query={"token": tkt_token1, "view": "json"}), None)
    assert ok_json["statusCode"] == 200
    assert "No sustituye un CFDI timbrado" in json.loads(ok_json["body"])["disclaimer"]

    ok_html = tickets.handler(_ev("GET", "/api/tickets/{ticketFolio}", path_params={"ticketFolio": folio1}, query={"token": tkt_token1, "view": "html"}), None)
    assert ok_html["statusCode"] == 200
    assert "Solicitar Factura CFDI 4.0" in ok_html["body"]

    # 4. Solicitar Factura CFDI 4.0 para ticket 1
    cfdi_res = tickets.handler(
        _ev(
            "POST",
            "/api/tickets/{ticketFolio}/cfdi-request",
            {
                "rfc_receptor": "XAXX010101000",
                "nombre_razon_social": "publico prueba",
                "cp_domicilio_fiscal": "06600",
                "regimen_fiscal_receptor": "616",
                "uso_cfdi": "G03",
            },
            path_params={"ticketFolio": folio1},
            query={"token": tkt_token1},
        ),
        None,
    )
    assert cfdi_res["statusCode"] == 200
    cfdi_body = json.loads(cfdi_res["body"])
    assert cfdi_body["fiscal_status"] == "CFDI_SOLICITADO"
    assert cfdi_body["cfdi_request"]["nombre_razon_social"] == "PUBLICO PRUEBA"
    assert cfdi_body["cfdi_request"]["forma_pago_sat"] == "03"

    # 5. Factura Global solo debe incluir el ticket 2 (PUBLICO_EN_GENERAL)
    fg_res = tickets.handler(_ev("GET", "/api/reports/factura-global", token=tok), None)
    assert fg_res["statusCode"] == 200
    fg = json.loads(fg_res["body"])
    assert fg["cfdi_global"]["RFC"] == "XAXX010101000"
    assert fg["cfdi_global"]["RegimenFiscal"] == "616"
    assert fg["total_tickets"] == 1
    assert fg["total_mxn"] == "50.00"

    fg_csv = tickets.handler(_ev("GET", "/api/reports/factura-global", token=tok, query={"format": "csv"}), None)
    assert fg_csv["statusCode"] == 200
    assert "XAXX010101000" in fg_csv["body"]

    # 6. Comercio marca CFDI_EMITIDO en ticket 1
    upd = tickets.handler(
        _ev("PATCH", "/api/tickets/{ticketFolio}/cfdi-status", {"fiscal_status": "CFDI_EMITIDO", "uuid_fiscal": "UUID-DEMO-123"}, token=tok, path_params={"ticketFolio": folio1}),
        None,
    )
    assert upd["statusCode"] == 200
    assert json.loads(upd["body"])["fiscal_status"] == "CFDI_EMITIDO"
