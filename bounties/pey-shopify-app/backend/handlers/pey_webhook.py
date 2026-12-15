"""Handler Lambda para recibir webhooks de pey y ejecutar orderMarkAsPaid en Shopify."""
from __future__ import annotations

import json
import os
from typing import Any

from services import crypto, db, shopify_graphql, tickets
from services.http import HttpError, headers_lower, json_response, raw_body


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        hdrs = headers_lower(event)
        body_str = raw_body(event)
        path_params = event.get("pathParameters") or {}
        shop_hint = str(path_params.get("shopDomain") or "").strip().lower()

        # Verificar firma Standard Webhooks sobre bytes crudos ANTES de parsear JSON cuando shopDomain viene en ruta.
        verified_raw = False
        if shop_hint:
            wh_secret_hint = crypto.get_secret(shop_hint, "pey-webhook-secret")
            if wh_secret_hint:
                try:
                    crypto.verify_standard_webhook(wh_secret_hint, hdrs, body_str)
                    verified_raw = True
                except Exception as exc:
                    raise HttpError(401, "INVALID_WEBHOOK_SIGNATURE", f"Firma invalida: {exc}") from exc

        try:
            payload = json.loads(body_str) if body_str else {}
        except json.JSONDecodeError as exc:
            raise HttpError(400, "INVALID_JSON", f"JSON invalido: {exc}") from exc

        data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        codi_qr_id = str(data.get("codiQrId") or data.get("qrId") or "")
        charge_id = db.lookup_charge_by_qr(codi_qr_id) if codi_qr_id else None
        if not charge_id:
            return json_response(200, {"ignored": True, "reason": "CHARGE_NOT_FOUND"})

        charge = db.get_charge(charge_id)
        if not charge:
            return json_response(200, {"ignored": True, "reason": "CHARGE_MISSING"})

        shop_domain = shop_hint or charge["shopDomain"]
        wh_secret = crypto.get_secret(shop_domain, "pey-webhook-secret")
        if wh_secret and not verified_raw:
            try:
                crypto.verify_standard_webhook(wh_secret, hdrs, body_str)
            except Exception as exc:
                raise HttpError(401, "INVALID_WEBHOOK_SIGNATURE", f"Firma invalida: {exc}") from exc
        elif not wh_secret and os.environ.get("PEY_MODE", "mock") == "live":
            raise HttpError(500, "MISSING_WEBHOOK_SECRET", "Falta configurar pey-webhook-secret")

        webhook_id = hdrs.get("webhook-id") or str(data.get("transactionId") or "")
        if webhook_id and not db.mark_webhook_once(webhook_id):
            return json_response(200, {"duplicate": True, "chargeId": charge_id})

        tx_id = str(data.get("transactionId") or webhook_id or f"tx_{charge_id}")
        if not db.record_transaction_once(tx_id, charge_id, data):
            return json_response(200, {"duplicate": True, "chargeId": charge_id})

        access_token = crypto.get_secret(shop_domain, "access-token")
        meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        tracking_key = str(data.get("trackingKey") or meta.get("trackingKey") or "")

        if charge["status"] in ("PAID", "OVERPAID"):
            new_count = int(charge.get("overpaymentCount") or 0) + 1
            db.update_charge_status(
                charge_id,
                shop_domain,
                charge["createdAt"],
                "OVERPAID",
                {"overpaymentCount": new_count, "lastOverpaymentTx": tx_id},
            )
            shopify_graphql.flag_order_overpayment(
                shop_domain,
                access_token,
                charge["shopifyOrderGid"],
                f"ALERTA CoDi: pago adicional sobre mismo QR (tx: {tx_id}, trackingKey: {tracking_key}).",
            )
            shopify_graphql.emit_cloudevent_optional(
                "com.tequio.channel.overpayment.v1",
                {"channel": "shopify", "shopDomain": shop_domain, "chargeId": charge_id, "transactionId": tx_id},
            )
            return json_response(200, {"status": "OVERPAID", "chargeId": charge_id, "transactionId": tx_id})

        tkt = tickets.create_ticket(
            shop_domain,
            order_id=str(charge.get("orderNumber") or charge_id),
            transaction_id=tx_id,
            num_ref=str(charge["numRef"]),
            tracking_key=tracking_key,
            amount_cents=int(charge["amountCents"]),
            date_paid=data.get("datePaid"),
            platform="shopify",
        )
        db.update_charge_status(
            charge_id,
            shop_domain,
            charge["createdAt"],
            "PAID",
            {
                "transactionId": tx_id,
                "trackingKey": tracking_key,
                "ticketFolio": tkt["ticket_folio"],
                "ticketUrl": tkt["ticket_url"],
                "fiscalStatus": tkt["fiscal_status"],
            },
        )
        shopify_graphql.mark_order_as_paid(
            shop_domain,
            access_token,
            charge["shopifyOrderGid"],
            f"CoDi confirmado via pey (tequio_transaction_id: {tx_id}, tequio_ticket_folio: {tkt['ticket_folio']}, "
            f"tequio_ticket_url: {tkt['ticket_url']}, tequio_fiscal_status: {tkt['fiscal_status']}, "
            f"numRef: {charge['numRef']}, trackingKey: {tracking_key}).",
        )
        shopify_graphql.emit_cloudevent_optional(
            "com.tequio.channel.sale.paid.v1",
            {
                "channel": "shopify",
                "shopDomain": shop_domain,
                "chargeId": charge_id,
                "orderNumber": charge.get("orderNumber"),
                "transactionId": tx_id,
                "amountCents": charge["amountCents"],
                "numRef": charge["numRef"],
            },
        )
        return json_response(
            200,
            {
                "status": "PAID",
                "chargeId": charge_id,
                "transactionId": tx_id,
                "ticketFolio": tkt["ticket_folio"],
                "ticketUrl": tkt["ticket_url"],
            },
        )
    except HttpError as exc:
        return json_response(exc.status, {"error": exc.code, "message": exc.message})
