"""POST /api/webhooks/pey[/{accountId}] y POST /api/demo/simulate-payment.

La firma se verifica sobre el cuerpo crudo (decodificado si API Gateway lo manda en base64).
"""
import json

from tequio import auth, config, ids, pey, sales, stdwh, webhooks
from tequio.http import ApiError, dispatch, headers, json_body, raw_body, response


def _account_from_path(event) -> str:
    account_id = (event.get("pathParameters") or {}).get("accountId") or config.demo_account_id()
    if not account_id or len(account_id) > 40:
        raise ApiError(404, "ACCOUNT_NOT_FOUND")
    return account_id


def _webhook(event):
    account_id = _account_from_path(event)
    result = webhooks.process(account_id, raw_body(event), headers(event), pey.webhook_secret_for(account_id))
    return response(200, result)


def _simulate(event):
    if not config.allow_simulation():
        raise ApiError(403, "SIMULATION_DISABLED")
    p = auth.principal(event)
    p.require("demo:simulate")
    body = json_body(event)
    sale = sales.get_sale(p.account_id, str(body.get("saleId") or ""))
    if not sale:
        raise ApiError(404, "SALE_NOT_FOUND")
    amount = body.get("amountCents", int(sale["amountCents"]))
    if not isinstance(amount, int) or isinstance(amount, bool) or amount < 1:
        raise ApiError(400, "INVALID_AMOUNT")
    live = config.pey_mode() == "live"
    secret = pey.simulation_secret_for(p.account_id) if live else pey.webhook_secret_for(p.account_id)
    tx_id = ("simtx_" if live else "mocktx_") + ids.ulid().lower()
    payload = pey.payment_payload(sale=sale, transaction_id=tx_id, amount_cents=amount, simulated=True)
    raw = json.dumps(payload, separators=(",", ":")).encode()
    signed = stdwh.signed_headers(secret, raw)
    results = [webhooks.process(p.account_id, raw, signed, secret, simulated=True)]
    if body.get("duplicate"):
        results.append(webhooks.process(p.account_id, raw, signed, secret, simulated=True))
    fresh = sales.get_sale(p.account_id, sale["saleId"])
    return response(200, {"simulated": True, "transactionId": tx_id, "results": results,
                          "sale": sales.to_public(fresh, p.role)})


ROUTES = {
    "POST /api/webhooks/pey": _webhook,
    "POST /api/webhooks/pey/{accountId}": _webhook,
    "POST /api/demo/simulate-payment": _simulate,
}


def handler(event, context=None):
    return dispatch(event, ROUTES)
