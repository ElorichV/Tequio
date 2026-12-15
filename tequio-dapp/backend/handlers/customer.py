"""Endpoints de Modo Cliente: perfiles de transferencia (CLABE) y verificador de recibos."""
from tequio import auth, customer
from tequio.http import dispatch, json_body, path_param, query, response

ROUTES = {
    "GET /api/customer/transfer-profiles": lambda e: response(200, customer.list_transfer_profiles(auth.principal(e))),
    "POST /api/customer/transfer-profiles": lambda e: response(201, customer.create_transfer_profile(auth.principal(e), json_body(e))),
    "DELETE /api/customer/transfer-profiles/{profileId}": lambda e: response(
        200, customer.delete_transfer_profile(auth.principal(e), path_param(e, "profileId"))
    ),
    "GET /api/customer/receipts/{saleId}": lambda e: response(
        200, customer.verify_receipt(path_param(e, "saleId"), query(e, "merchantId"), auth.principal(e))
    ),
}


def handler(event, context=None):
    return dispatch(event, ROUTES)
