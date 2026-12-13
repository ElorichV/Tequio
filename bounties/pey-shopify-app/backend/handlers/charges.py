"""Handler Lambda para la pagina /pagar/shopify/ y la Embedded Admin UI (JWT)."""
from __future__ import annotations

import os
import time
from typing import Any

from services import crypto, db, pey_client, shopify_graphql
from services.http import HttpError, headers_lower, json_response, parse_json_body


def _require_shopify_jwt(event: dict[str, Any]) -> str:
    hdrs = headers_lower(event)
    auth = hdrs.get("authorization", "")
    if not auth.startswith("Bearer "):
        raise HttpError(401, "UNAUTHORIZED", "Falta Bearer session token")
    token = auth[7:].strip()
    api_secret = crypto.get_app_secret("shopify-api-secret", "SHOPIFY_API_SECRET")
    api_key = crypto.get_app_secret("shopify-api-key", "SHOPIFY_API_KEY")
    try:
        payload = crypto.verify_shopify_session_jwt(token, api_secret, expected_aud=api_key)
    except ValueError as exc:
        raise HttpError(401, "INVALID_JWT", str(exc)) from exc
    return payload["shopDomain"]


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        route = event.get("routeKey") or ""
        path_params = event.get("pathParameters") or {}

        if route.startswith("GET /api/shopify/v1/charges/"):
            charge_id = path_params.get("chargeId", "")
            charge = db.get_charge(charge_id)
            if not charge:
                raise HttpError(404, "CHARGE_NOT_FOUND", "Cargo no encontrado")
            return json_response(200, charge)

        if route.endswith("/reconcile"):
            charge_id = path_params.get("chargeId", "")
            charge = db.get_charge(charge_id)
            if not charge:
                raise HttpError(404, "CHARGE_NOT_FOUND", "Cargo no encontrado")
            if charge["status"] == "PENDING" and charge.get("codiQrId"):
                shop_domain = charge["shopDomain"]
                api_key = crypto.get_secret(shop_domain, "pey-api-key")
                tx = pey_client.fetch_qr_transaction_status(api_key=api_key, codi_qr_id=charge["codiQrId"])
                items = tx.get("items") if isinstance(tx.get("items"), list) else []
                is_paid = tx.get("status") in ("PAID", "COMPLETED") or any(
                    isinstance(item, dict) and item.get("status") in ("PAID", "COMPLETED") for item in items
                )
                if is_paid:
                    db.update_charge_status(charge_id, shop_domain, charge["createdAt"], "PAID")
                    access_token = crypto.get_secret(shop_domain, "access-token")
                    shopify_graphql.mark_order_as_paid(
                        shop_domain,
                        access_token,
                        charge["shopifyOrderGid"],
                        f"CoDi conciliado via GET /transaction/codi/qr (numRef: {charge['numRef']}).",
                    )
                    charge = db.get_charge(charge_id)
            return json_response(200, charge)

        if route.endswith("/pn"):
            charge_id = path_params.get("chargeId", "")
            _, body = parse_json_body(event)
            phone = str(body.get("phoneNumber") or "").strip()
            if len(phone) != 10 or not phone.isdigit():
                raise HttpError(400, "INVALID_PHONE", "phoneNumber debe tener 10 digitos")
            charge = db.get_charge(charge_id)
            if not charge:
                raise HttpError(404, "CHARGE_NOT_FOUND", "Cargo no encontrado")
            shop = db.get_shop(charge["shopDomain"])
            if not shop:
                raise HttpError(404, "SHOP_NOT_FOUND", "Tienda no encontrada")
            api_key = crypto.get_secret(charge["shopDomain"], "pey-api-key")
            res = pey_client.create_qr_or_push(
                api_key=api_key,
                bank_account_id=shop["bankAccountId"],
                amount_cents=int(charge["amountCents"]),
                concept=f"Shopify {charge.get('orderNumber', '')}",
                mode="pn",
                phone_number=phone,
                expiration_seconds=int(os.environ.get("QR_EXPIRATION_SECONDS", "600")),
            )
            return json_response(200, {"sent": True, "numRef": res["numRef"], "simulated": res["simulated"]})

        if route == "POST /api/shopify/v1/admin/config":
            shop_domain = _require_shopify_jwt(event)
            _, body = parse_json_body(event)
            bank_id = str(body.get("bankAccountId") or "").strip()
            pey_api_key = str(body.get("peyApiKey") or "").strip()
            pey_wh_secret = str(body.get("peyWebhookSecret") or "").strip()
            if not bank_id:
                raise HttpError(400, "MISSING_BANK_ACCOUNT", "bankAccountId es obligatorio")
            if pey_api_key:
                crypto.put_secret(shop_domain, "pey-api-key", pey_api_key)
            if pey_wh_secret:
                crypto.put_secret(shop_domain, "pey-webhook-secret", pey_wh_secret)
            existing = db.get_shop(shop_domain) or {"shopDomain": shop_domain, "installedAt": int(time.time())}
            existing["bankAccountId"] = bank_id
            db.save_shop(existing)
            return json_response(200, {"saved": True, "shopDomain": shop_domain, "bankAccountId": bank_id})

        if route == "GET /api/shopify/v1/admin/orders":
            shop_domain = _require_shopify_jwt(event)
            items = db.list_shop_charges(shop_domain)
            return json_response(200, {"shopDomain": shop_domain, "orders": items})

        raise HttpError(404, "NOT_FOUND", "Ruta no encontrada")
    except HttpError as exc:
        return json_response(exc.status, {"error": exc.code, "message": exc.message})
