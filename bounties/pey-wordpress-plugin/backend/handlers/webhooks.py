"""Handler Lambda para recibir webhooks firmados de pey y notificar a WordPress."""
from __future__ import annotations

import json
import os
from typing import Any

from services import crypto, db, tickets
from services.http import HttpError, headers_lower, json_response, raw_body
from services.wp_notifier import emit_cloudevent_optional, notify_wordpress


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        hdrs = headers_lower(event)
        body_str = raw_body(event)
        path_params = event.get("pathParameters") or {}
        site_id_hint = path_params.get("siteId", "")

        # Verificar firma Standard Webhooks sobre bytes crudos ANTES de parsear JSON cuando siteId viene en ruta.
        verified_raw = False
        if site_id_hint:
            wh_secret_hint = crypto.get_secret(site_id_hint, "pey-webhook-secret")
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
        payment_link_id = str(data.get("paymentLinkId") or "")

        charge_id = None
        if codi_qr_id:
            charge_id = db.lookup_charge_by_qr(codi_qr_id)
        if not charge_id and payment_link_id:
            charge_id = db.lookup_charge_by_link(payment_link_id)
        if not charge_id:
            return json_response(200, {"ignored": True, "reason": "CHARGE_NOT_FOUND"})

        charge = db.get_charge(charge_id)
        if not charge:
            return json_response(200, {"ignored": True, "reason": "CHARGE_MISSING"})

        site_id = site_id_hint or charge["siteId"]
        site = db.get_site(site_id)
        if not site:
            raise HttpError(404, "SITE_NOT_FOUND", "Sitio no encontrado")

        wh_secret = crypto.get_secret(site_id, "pey-webhook-secret")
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

        wp_secret = crypto.get_secret(site_id, "wp-secret")
        meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        tracking_key = str(data.get("trackingKey") or meta.get("trackingKey") or "")

        # Caso borde oficial de pey: un mismo QR puede pagarse mas de una vez antes de expirar.
        if charge["status"] in ("PAID", "OVERPAID"):
            new_count = int(charge.get("overpaymentCount") or 0) + 1
            db.update_charge_status(
                charge_id,
                site_id,
                charge["createdAt"],
                "OVERPAID",
                {"overpaymentCount": new_count, "lastOverpaymentTx": tx_id},
            )
            notify_wordpress(
                webhook_url=site["wpWebhookUrl"],
                wp_secret=wp_secret,
                payload={
                    "event": "charge.overpayment",
                    "chargeId": charge_id,
                    "orderId": charge["orderId"],
                    "transactionId": tx_id,
                    "trackingKey": tracking_key,
                    "amountCents": charge["amountCents"],
                },
            )
            emit_cloudevent_optional(
                "com.tequio.channel.overpayment.v1",
                {"channel": "wordpress", "siteId": site_id, "chargeId": charge_id, "transactionId": tx_id},
            )
            return json_response(200, {"status": "OVERPAID", "chargeId": charge_id, "transactionId": tx_id})

        tkt = tickets.create_ticket(
            site_id,
            order_id=str(charge["orderId"]),
            transaction_id=tx_id,
            num_ref=str(charge["numRef"]),
            tracking_key=tracking_key,
            amount_cents=int(charge["amountCents"]),
            date_paid=data.get("datePaid"),
            platform="wordpress",
        )
        db.update_charge_status(
            charge_id,
            site_id,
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
        notify_wordpress(
            webhook_url=site["wpWebhookUrl"],
            wp_secret=wp_secret,
            payload={
                "event": "charge.paid",
                "chargeId": charge_id,
                "orderId": charge["orderId"],
                "transactionId": tx_id,
                "trackingKey": tracking_key,
                "numRef": charge["numRef"],
                "amountCents": charge["amountCents"],
                "ticketFolio": tkt["ticket_folio"],
                "ticketUrl": tkt["ticket_url"],
                "fiscalStatus": tkt["fiscal_status"],
            },
        )
        emit_cloudevent_optional(
            "com.tequio.channel.sale.paid.v1",
            {
                "channel": "wordpress",
                "siteId": site_id,
                "chargeId": charge_id,
                "orderId": charge["orderId"],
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
