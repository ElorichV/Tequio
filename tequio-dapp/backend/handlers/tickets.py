"""Endpoints de Ticket Digital de Compra, Autofacturacion CFDI 4.0 y Factura Global."""
from __future__ import annotations

from tequio import auth, tickets
from tequio.http import dispatch, json_body, path_param, query, response


def _get_ticket(e):
    folio = path_param(e, "ticketFolio")
    token = query(e, "token") or ""
    ticket = tickets.get_ticket(folio, token)
    view = (query(e, "view") or "").lower()
    hdrs = {str(k).lower(): str(v) for k, v in (e.get("headers") or {}).items()}
    accept = hdrs.get("accept", "").lower()
    if view == "html" or ("text/html" in accept and view != "json"):
        return {
            "statusCode": 200,
            "headers": {"content-type": "text/html; charset=utf-8", "cache-control": "no-store"},
            "body": tickets.render_ticket_html(ticket, token),
        }
    return response(200, ticket)


def _factura_global(e):
    p = auth.principal(e)
    report = tickets.factura_global_report(p.account_id, query(e, "from"), query(e, "to"))
    if (query(e, "format") or "").lower() == "csv":
        return {
            "statusCode": 200,
            "headers": {
                "content-type": "text/csv; charset=utf-8",
                "content-disposition": f'attachment; filename="factura-global-{report["from"]}.csv"',
                "cache-control": "no-store",
            },
            "body": tickets.factura_global_csv(report),
        }
    return response(200, report)


ROUTES = {
    "GET /api/tickets/{ticketFolio}": _get_ticket,
    "POST /api/tickets/{ticketFolio}/cfdi-request": lambda e: response(
        200, tickets.submit_cfdi_request(path_param(e, "ticketFolio"), query(e, "token"), json_body(e))
    ),
    "PATCH /api/tickets/{ticketFolio}/cfdi-status": lambda e: response(
        200, tickets.update_cfdi_status(auth.principal(e).account_id, path_param(e, "ticketFolio"), json_body(e))
    ),
    "GET /api/reports/factura-global": _factura_global,
}


def handler(event, context=None):
    return dispatch(event, ROUTES)
