"""Handler Lambda para registro multi-sitio de tiendas WordPress/WooCommerce."""
from __future__ import annotations

import secrets
import time
from typing import Any

from services import crypto, db
from services.http import HttpError, json_response, parse_body


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        _, body = parse_body(event)
        site_url = str(body.get("siteUrl") or "").strip().rstrip("/")
        webhook_url = str(body.get("wpWebhookUrl") or "").strip()
        pey_api_key = str(body.get("peyApiKey") or "").strip()
        pey_webhook_secret = str(body.get("peyWebhookSecret") or "").strip()
        bank_account_id = str(body.get("bankAccountId") or "").strip()

        if not site_url or not bank_account_id:
            raise HttpError(400, "MISSING_FIELDS", "siteUrl y bankAccountId son obligatorios")

        site_id = str(body.get("siteId") or f"wp_{secrets.token_hex(6)}")
        wp_secret = str(body.get("wpSecret") or secrets.token_hex(24))

        if not webhook_url:
            webhook_url = f"{site_url}/wp-json/pey-codi/v1/webhook"

        if pey_api_key:
            crypto.put_secret(site_id, "pey-api-key", pey_api_key)
        if pey_webhook_secret:
            crypto.put_secret(site_id, "pey-webhook-secret", pey_webhook_secret)
        crypto.put_secret(site_id, "wp-secret", wp_secret)

        db.save_site(
            {
                "siteId": site_id,
                "siteUrl": site_url,
                "wpWebhookUrl": webhook_url,
                "bankAccountId": bank_account_id,
                "createdAt": int(time.time()),
            }
        )
        return json_response(
            201,
            {
                "siteId": site_id,
                "wpSecret": wp_secret,
                "wpWebhookUrl": webhook_url,
                "bankAccountId": bank_account_id,
            },
        )
    except HttpError as exc:
        return json_response(exc.status, {"error": exc.code, "message": exc.message})
