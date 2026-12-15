"""Handler Lambda para webhooks obligatorios de privacidad de Shopify.

Topics: customers/data_request, customers/redact, shop/redact.
Devuelve estrictamente 401 si X-Shopify-Hmac-Sha256 es invalido.
"""
from __future__ import annotations

from typing import Any

from services import crypto, db
from services.http import HttpError, headers_lower, json_response, parse_json_body


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        hdrs = headers_lower(event)
        raw, body = parse_json_body(event)
        api_secret = crypto.get_app_secret("shopify-api-secret", "SHOPIFY_API_SECRET")
        if not crypto.verify_shopify_webhook_hmac(raw, hdrs.get("x-shopify-hmac-sha256", ""), api_secret):
            raise HttpError(401, "INVALID_HMAC", "HMAC de cumplimiento Shopify invalido")

        topic = hdrs.get("x-shopify-topic", "unknown")
        shop_domain = (hdrs.get("x-shopify-shop-domain") or body.get("shop_domain") or "").strip().lower()

        if shop_domain:
            db.log_compliance_event(topic, shop_domain, body)

        if topic == "shop/redact" and shop_domain:
            db.delete_shop(shop_domain)
            crypto.delete_shop_secrets(shop_domain)

        return json_response(200, {"ok": True, "topic": topic, "shopDomain": shop_domain})
    except HttpError as exc:
        return json_response(exc.status, {"error": exc.code, "message": exc.message})
