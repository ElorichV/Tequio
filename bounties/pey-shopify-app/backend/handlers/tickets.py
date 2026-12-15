"""Handler Lambda para Ticket Digital de Compra, CFDI 4.0 y Factura Global (Shopify Bounty)."""
from __future__ import annotations

from typing import Any

from services import tickets
from services.http import HttpError, headers_lower, json_response, parse_json_body


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        route = event.get("routeKey") or ""
        path_params = event.get("pathParameters") or {}
        qs = event.get("queryStringParameters") or {}
        hdrs = headers_lower(event)
        folio = str(path_params.get("ticketFolio") or "").strip()

        if route.startswith("GET /api/tickets/"):
            token = str(qs.get("token") or "")
            tkt = tickets.get_ticket(folio, token)
            view = str(qs.get("view") or "").lower()
            if view == "html" or ("text/html" in hdrs.get("accept", "").lower() and view != "json"):
                return {
                    "statusCode": 200,
                    "headers": {"content-type": "text/html; charset=utf-8", "cache-control": "no-store"},
                    "body": tickets.render_ticket_html(tkt, token),
                }
            return json_response(200, tkt)

        if route.endswith("/cfdi-request"):
            _, body = parse_json_body(event)
            return json_response(200, tickets.submit_cfdi_request(folio, qs.get("token"), body))

        if route.endswith("/cfdi-status"):
            _, body = parse_json_body(event)
            return json_response(200, tickets.update_cfdi_status(folio, body))

        if route.startswith("GET /api/reports/factura-global"):
            shop_domain = str(qs.get("shopDomain") or "tequio-cafe-demo.myshopify.com").strip().lower()
            report = tickets.factura_global_report(shop_domain, qs.get("from"), qs.get("to"))
            if str(qs.get("format") or "").lower() == "csv":
                return {
                    "statusCode": 200,
                    "headers": {
                        "content-type": "text/csv; charset=utf-8",
                        "content-disposition": f'attachment; filename="shopify-factura-global-{report["from"]}.csv"',
                    },
                    "body": tickets.factura_global_csv(report),
                }
            return json_response(200, report)

        raise HttpError(404, "NOT_FOUND", "Ruta no encontrada")
    except HttpError as exc:
        return json_response(exc.status, {"error": exc.code, "message": exc.message})
