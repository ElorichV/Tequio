"""Handler Lambda de salud y metricas por tienda WordPress."""
from __future__ import annotations

import os
from typing import Any

from services import db
from services.http import json_response


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    route = event.get("routeKey") or ""
    if route == "GET /wp/v1/health":
        return json_response(200, {"ok": True, "service": "wp-codi-bounty", "mode": os.environ.get("PEY_MODE", "mock")})
    site_id = (event.get("pathParameters") or {}).get("siteId", "")
    items = db.list_site_charges(site_id)
    paid = sum(1 for x in items if x.get("status") in ("PAID", "OVERPAID"))
    return json_response(200, {"siteId": site_id, "totalCharges": len(items), "paidCharges": paid, "recent": items[:20]})
