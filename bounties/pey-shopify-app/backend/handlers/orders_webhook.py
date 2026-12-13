"""Handler Lambda para webhook orders/create de Shopify.

Genera el cobro CoDi al crearse la orden para que la Thank You Extension no necesite network_access.
"""
from __future__ import annotations

import os
import secrets
import time
from typing import Any

from services import crypto, db, pey_client
from services.http import HttpError, headers_lower, json_response, parse_json_body


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        hdrs = headers_lower(event)
        raw, body = parse_json_body(event)
        api_secret = crypto.get_app_secret("shopify-api-secret", "SHOPIFY_API_SECRET")
        if api_secret and not crypto.verify_shopify_webhook_hmac(raw, hdrs.get("x-shopify-hmac-sha256", ""), api_secret):
            raise HttpError(401, "INVALID_HMAC", "Firma X-Shopify-Hmac-Sha256 invalida")

        shop_domain = hdrs.get("x-shopify-shop-domain", "").strip().lower()
        if not shop_domain:
            raise HttpError(400, "MISSING_SHOP_DOMAIN", "Falta X-Shopify-Shop-Domain")

        shop = db.get_shop(shop_domain)
        if not shop or not shop.get("bankAccountId"):
            return json_response(200, {"ignored": True, "reason": "SHOP_NOT_CONFIGURED"})

        gateway = str(body.get("gateway") or "").lower()
        gateways = [str(g).lower() for g in (body.get("payment_gateway_names") or [])]
        if "codi" not in gateway and not any("codi" in g for g in gateways):
            return json_response(200, {"ignored": True, "reason": "NOT_CODI_GATEWAY"})

        total_str = str(body.get("total_price") or "0.01")
        amount_cents = max(1, int(round(float(total_str) * 100)))
        order_id = str(body.get("id") or "")
        order_gid = str(body.get("admin_graphql_api_id") or f"gid://shopify/Order/{order_id}")
        order_number = str(body.get("name") or f"#{order_id}")

        api_key = crypto.get_secret(shop_domain, "pey-api-key")
        exp = int(os.environ.get("QR_EXPIRATION_SECONDS", "600"))
        pey_res = pey_client.create_qr_or_push(
            api_key=api_key,
            bank_account_id=shop["bankAccountId"],
            amount_cents=amount_cents,
            concept=f"Shopify {order_number}",
            mode="qr",
            expiration_seconds=exp,
        )

        charge_id = f"shpchg_{secrets.token_hex(6)}"
        now = int(time.time())
        charge = {
            "chargeId": charge_id,
            "shopDomain": shop_domain,
            "shopifyOrderId": order_id,
            "shopifyOrderGid": order_gid,
            "orderNumber": order_number,
            "amountCents": amount_cents,
            "currency": "MXN",
            "status": "PENDING",
            "codiQrId": pey_res["codiQrId"],
            "qrString": pey_res["qrString"],
            "numRef": pey_res["numRef"],
            "expiresAt": pey_res["expiresAt"],
            "simulated": bool(pey_res.get("simulated")),
            "createdAt": str(now),
        }
        db.save_charge(charge)
        return json_response(201, charge)
    except HttpError as exc:
        return json_response(exc.status, {"error": exc.code, "message": exc.message})
