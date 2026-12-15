"""POST/GET /api/sales, GET /api/sales/{saleId}, POST /api/sales/{saleId}/deliver."""
from tequio import auth, ledger, sales
from tequio.http import ApiError, dispatch, json_body, path_param, query, response


def _get(event):
    p = auth.principal(event)
    p.require("sales:read")
    sale = sales.get_sale(p.account_id, path_param(event, "saleId"))
    if not sale:
        raise ApiError(404, "SALE_NOT_FOUND")
    return response(200, sales.to_public(sale, p.role))


ROUTES = {
    "POST /api/sales": lambda e: response(201, sales.create_sale(auth.principal(e), json_body(e))),
    "GET /api/sales": lambda e: response(200, ledger.list_sales(auth.principal(e), query(e, "date"))),
    "GET /api/sales/{saleId}": _get,
    "POST /api/sales/{saleId}/deliver": lambda e: response(
        200, sales.deliver(auth.principal(e), path_param(e, "saleId"), json_body(e).get("otp"))),
}


def handler(event, context=None):
    return dispatch(event, ROUTES)
