"""GET/POST /api/bank-accounts, POST /api/bank-accounts/{id}/refresh."""
from tequio import auth, bank
from tequio.http import dispatch, json_body, path_param, response

ROUTES = {
    "GET /api/bank-accounts": lambda e: response(200, bank.list_accounts(auth.principal(e))),
    "POST /api/bank-accounts": lambda e: response(201, bank.register(auth.principal(e), json_body(e))),
    "POST /api/bank-accounts/{id}/refresh": lambda e: response(200, bank.refresh(auth.principal(e), path_param(e, "id"))),
}


def handler(event, context=None):
    return dispatch(event, ROUTES)
