"""POST /api/ledger/cash, GET /api/ledger/summary, GET /api/ledger/alerts."""
from tequio import auth, ledger
from tequio.http import dispatch, json_body, query, response

ROUTES = {
    "POST /api/ledger/cash": lambda e: response(201, ledger.add_cash(auth.principal(e), json_body(e))),
    "GET /api/ledger/summary": lambda e: response(
        200, ledger.summary(auth.principal(e), query(e, "merchantId"), query(e, "date"))),
    "GET /api/ledger/alerts": lambda e: response(200, ledger.alerts(auth.principal(e))),
}


def handler(event, context=None):
    return dispatch(event, ROUTES)
