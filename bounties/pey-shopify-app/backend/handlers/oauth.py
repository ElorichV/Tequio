"""Handler Lambda para OAuth 2.0 de Shopify (inicio y callback HMAC)."""
from __future__ import annotations

import json
import os
import secrets
import time
import urllib.request
from typing import Any
from urllib.parse import urlencode

from services import crypto, db
from services.http import HttpError, json_response, redirect_response


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        route = event.get("routeKey") or ""
        params = dict(event.get("queryStringParameters") or {})
        shop = str(params.get("shop") or "").strip().lower()
        api_key = crypto.get_app_secret("shopify-api-key", "SHOPIFY_API_KEY")
        api_secret = crypto.get_app_secret("shopify-api-secret", "SHOPIFY_API_SECRET")

        if route.endswith("/auth"):
            if not shop or not shop.endswith(".myshopify.com"):
                raise HttpError(400, "INVALID_SHOP", "shop debe terminar en .myshopify.com")
            state = secrets.token_hex(12)
            redirect_uri = os.environ.get("OAUTH_REDIRECT_URI", "").strip()
            if not redirect_uri:
                hdrs = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
                host = hdrs.get("x-forwarded-host") or hdrs.get("host") or (event.get("requestContext") or {}).get("domainName") or "example.cloudfront.net"
                redirect_uri = f"https://{host}/api/shopify/auth/callback"
            qs = urlencode({
                "client_id": api_key,
                "scope": "read_orders,write_orders",
                "redirect_uri": redirect_uri,
                "state": state,
            })
            return redirect_response(f"https://{shop}/admin/oauth/authorize?{qs}")

        # Callback OAuth
        if not crypto.verify_shopify_oauth_hmac(params, api_secret):
            raise HttpError(401, "INVALID_HMAC", "Firma HMAC de Shopify invalida")
        code = str(params.get("code") or "")
        if not shop or not code:
            raise HttpError(400, "MISSING_OAUTH_PARAMS", "Faltan shop o code")

        if os.environ.get("SHOPIFY_MODE", "mock") == "live":
            req = urllib.request.Request(
                f"https://{shop}/admin/oauth/access_token",
                data=json.dumps({"client_id": api_key, "client_secret": api_secret, "code": code}).encode("utf-8"),
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                token_data = json.loads(resp.read().decode("utf-8"))
            access_token = token_data["access_token"]
        else:
            access_token = f"shpat_mock_{secrets.token_hex(12)}"

        crypto.put_secret(shop, "access-token", access_token)
        db.save_shop({"shopDomain": shop, "installedAt": int(time.time()), "bankAccountId": ""})
        return json_response(200, {"installed": True, "shopDomain": shop})
    except HttpError as exc:
        return json_response(exc.status, {"error": exc.code, "message": exc.message})
