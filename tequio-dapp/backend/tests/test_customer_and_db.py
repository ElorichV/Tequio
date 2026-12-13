"""Pruebas de DynamoDB para modos MERCHANT vs CUSTOMER, perfiles CLABE y verificador de recibos."""
from __future__ import annotations

import json

from handlers import auth, customer, sales
from tequio import accounts, db, secrets_store


def _ev(method: str, path: str, body: dict | None = None, token: str | None = None, path_params: dict | None = None):
    hdrs = {}
    if token:
        hdrs["authorization"] = f"Bearer {token}"
    return {
        "version": "2.0",
        "routeKey": f"{method} {path}",
        "rawPath": path,
        "headers": hdrs,
        "pathParameters": path_params or {},
        "body": json.dumps(body) if body is not None else "",
        "isBase64Encoded": False,
        "requestContext": {"http": {"method": method, "path": path}},
    }


def test_account_modes_merchant_and_customer(aws):
    merchant = accounts.create_account(
        {"displayName": "Papeleria Rosa", "businessKeyword": "nopal", "loginHandle": "rosa_biz", "pin": "123456", "entityType": "PERSON", "accountMode": "MERCHANT"}
    )
    assert merchant["accountMode"] == "MERCHANT"
    assert db.get(db.acc_pk(merchant["accountId"]), "PROFILE")["accountMode"] == "MERCHANT"

    cust = accounts.create_account(
        {"displayName": "Axel Cliente", "businessKeyword": "axel", "loginHandle": "axel_cli", "pin": "654321", "entityType": "PERSON", "accountMode": "CUSTOMER"}
    )
    assert cust["accountMode"] == "CUSTOMER"
    assert db.get(db.acc_pk(cust["accountId"]), "PROFILE")["accountMode"] == "CUSTOMER"


def test_customer_transfer_profiles_clabe_security_and_arco_delete(aws):
    cust = accounts.create_account(
        {"displayName": "Axel Cliente", "businessKeyword": "axel", "loginHandle": "axel_cli2", "pin": "654321", "entityType": "PERSON", "accountMode": "CUSTOMER"}
    )
    token = cust["sessionToken"]

    # CLABE invalida (digito verificador malo) -> 400
    bad = customer.handler(
        _ev("POST", "/api/customer/transfer-profiles", {"alias": "Mi cuenta", "beneficiaryName": "Axel", "clabe": "032180000118359718", "purpose": "REFUND"}, token=token),
        None,
    )
    assert bad["statusCode"] == 400

    # CLABE valida -> 201, solo clabeLast4 en DynamoDB y CLABE completa cifrada en SSM
    ok = customer.handler(
        _ev("POST", "/api/customer/transfer-profiles", {"alias": "Mi reembolso", "beneficiaryName": "Axel Linares", "clabe": "032180000118359719", "purpose": "REFUND"}, token=token),
        None,
    )
    assert ok["statusCode"] == 201
    prof = json.loads(ok["body"])
    assert prof["clabeLast4"] == "9719"
    assert prof["bankCode"] == "032"
    assert prof["bankName"] == "IXE"
    assert "clabe" not in prof

    # Verificar que en DynamoDB NO existe la CLABE completa en texto plano
    raw_items = db.table().scan()["Items"]
    assert "032180000118359719" not in json.dumps(raw_items, default=str)

    # Verificar que en SSM SecureString SI quedo cifrada
    ssm_val = secrets_store.get(secrets_store.path("users", cust["userId"], "tprofiles", prof["profileId"], "clabe"))
    assert ssm_val == "032180000118359719"

    # Listar perfiles
    lst = customer.handler(_ev("GET", "/api/customer/transfer-profiles", token=token), None)
    assert lst["statusCode"] == 200
    assert len(json.loads(lst["body"])) == 1

    # Eliminar perfil (ARCO) -> borra DynamoDB y SSM
    dele = customer.handler(
        _ev("DELETE", "/api/customer/transfer-profiles/{profileId}", token=token, path_params={"profileId": prof["profileId"]}),
        None,
    )
    assert dele["statusCode"] == 200
    assert secrets_store.get(secrets_store.path("users", cust["userId"], "tprofiles", prof["profileId"], "clabe")) is None


def test_customer_verify_receipt_without_pii(aws):
    merchant = accounts.create_account(
        {"displayName": "Tienda Sol", "businessKeyword": "sol", "loginHandle": "sol_biz", "pin": "123456", "entityType": "PERSON", "accountMode": "MERCHANT"}
    )
    sale_res = sales.handler(
        _ev("POST", "/api/sales", {"amountCents": 1, "concept": "Lapiz", "method": "CODI_QR"}, token=merchant["sessionToken"]),
        None,
    )
    assert sale_res["statusCode"] == 201
    sale_id = json.loads(sale_res["body"])["saleId"]

    rec_res = customer.handler(
        _ev("GET", "/api/customer/receipts/{saleId}", token=merchant["sessionToken"], path_params={"saleId": sale_id}),
        None,
    )
    assert rec_res["statusCode"] == 200
    rec = json.loads(rec_res["body"])
    assert rec["saleId"] == sale_id
    assert rec["amountCents"] == 1
    assert "clabe" not in json.dumps(rec)
