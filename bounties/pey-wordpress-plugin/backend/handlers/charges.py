"""Handler Lambda para crear, consultar y conciliar cobros CoDi de WooCommerce/WP."""
from __future__ import annotations

import os
import secrets
import time
from typing import Any

from services import crypto, db, pey_client
from services.http import HttpError, headers_lower, json_response, parse_body
from services.wp_notifier import notify_wordpress


def _require_wp_auth(event: dict[str, Any], raw: str) -> dict[str, Any]:
    hdrs = headers_lower(event)
    site_id = hdrs.get("x-wp-site-id", "")
    ts = hdrs.get("x-wp-timestamp", "")
    sig = hdrs.get("x-wp-signature", "")
    if not site_id:
        raise HttpError(401, "UNAUTHORIZED", "Falta X-WP-Site-Id")
    site = db.get_site(site_id)
    if not site:
        raise HttpError(404, "SITE_NOT_FOUND", "Sitio no registrado")
    secret = crypto.get_secret(site_id, "wp-secret")
    if not crypto.verify_wp_signature(secret, ts, raw, sig):
        raise HttpError(401, "INVALID_SIGNATURE", "Firma X-WP-Signature invalida o expirada")
    return site


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        route = event.get("routeKey") or ""
        path_params = event.get("pathParameters") or {}

        if route.startswith("GET /wp/v1/charges/"):
            charge_id = path_params.get("chargeId", "")
            charge = db.get_charge(charge_id)
            if not charge:
                raise HttpError(404, "CHARGE_NOT_FOUND", "Cargo no encontrado")
            return json_response(200, charge)

        if route.endswith("/reconcile"):
            raw, _ = parse_body(event)
            site = _require_wp_auth(event, raw)
            charge_id = path_params.get("chargeId", "")
            charge = db.get_charge(charge_id)
            if not charge or charge["siteId"] != site["siteId"]:
                raise HttpError(404, "CHARGE_NOT_FOUND", "Cargo no encontrado")
            if charge["status"] == "PENDING" and charge.get("codiQrId"):
                api_key = crypto.get_secret(site["siteId"], "pey-api-key")
                tx = pey_client.fetch_qr_transaction_status(api_key=api_key, codi_qr_id=charge["codiQrId"])
                items = tx.get("items") if isinstance(tx.get("items"), list) else []
                is_paid = tx.get("status") in ("PAID", "COMPLETED") or any(
                    isinstance(item, dict) and item.get("status") in ("PAID", "COMPLETED") for item in items
                )
                if is_paid:
                    db.update_charge_status(charge_id, site["siteId"], charge["createdAt"], "PAID")
                    wp_secret = crypto.get_secret(site["siteId"], "wp-secret")
                    notify_wordpress(
                        webhook_url=site["wpWebhookUrl"],
                        wp_secret=wp_secret,
                        payload={"event": "charge.paid", "chargeId": charge_id, "orderId": charge["orderId"], "status": "PAID"},
                    )
                    charge = db.get_charge(charge_id)
            return json_response(200, charge)

        # POST /wp/v1/charges
        raw, body = parse_body(event)
        site = _require_wp_auth(event, raw)

        order_id = str(body.get("orderId") or "").strip()
        amount_cents = int(body.get("amountCents") or 0)
        mode = str(body.get("mode") or "qr").lower()
        concept = str(body.get("concept") or f"Pedido #{order_id or 'WP'}")
        phone = str(body.get("phoneNumber") or "")
        if not order_id or amount_cents <= 0:
            raise HttpError(400, "INVALID_CHARGE", "orderId y amountCents > 0 son obligatorios")
        if mode not in ("qr", "pn", "payment_link"):
            raise HttpError(400, "INVALID_MODE", "mode debe ser qr, pn o payment_link")

        api_key = crypto.get_secret(site["siteId"], "pey-api-key")
        exp = int(os.environ.get("QR_EXPIRATION_SECONDS", "600"))
        pey_res = pey_client.create_codi_charge(
            api_key=api_key,
            bank_account_id=site["bankAccountId"],
            amount_cents=amount_cents,
            concept=concept,
            mode=mode,
            phone_number=phone,
            expiration_seconds=exp,
            success_url=str(body.get("returnUrl") or ""),
            back_url=str(body.get("cancelUrl") or ""),
            client_reference_id=order_id,
        )
        now = int(time.time())
        charge_id = f"wpchg_{secrets.token_hex(6)}"
        charge = {
            "chargeId": charge_id,
            "siteId": site["siteId"],
            "orderId": order_id,
            "orderKey": str(body.get("orderKey") or ""),
            "amountCents": amount_cents,
            "currency": "MXN",
            "mode": mode,
            "status": "PENDING",
            "numRef": pey_res["numRef"],
            "codiQrId": pey_res.get("codiQrId", ""),
            "qrString": pey_res.get("qrString", ""),
            "paymentLinkId": pey_res.get("paymentLinkId", ""),
            "paymentLinkUrl": pey_res.get("paymentLinkUrl", ""),
            "expiresAt": pey_res["expiresAt"],
            "simulated": bool(pey_res.get("simulated")),
            "createdAt": str(now),
        }
        db.save_charge(charge)
        return json_response(201, charge)
    except HttpError as exc:
        return json_response(exc.status, {"error": exc.code, "message": exc.message})
