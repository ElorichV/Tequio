"""Cliente Shopify Admin GraphQL API (2026-01) con soporte SHOPIFY_MODE=mock|live."""
from __future__ import annotations

import json
import os
import time
import urllib.request
from typing import Any

ORDER_MARK_AS_PAID_MUTATION = """
mutation OrderMarkAsPaid($input: OrderMarkAsPaidInput!) {
  orderMarkAsPaid(input: $input) {
    order { id displayFinancialStatus }
    userErrors { field message }
  }
}
"""

ORDER_UPDATE_MUTATION = """
mutation OrderUpdate($input: OrderInput!) {
  orderUpdate(input: $input) {
    order { id note tags }
    userErrors { field message }
  }
}
"""


def _graphql(shop_domain: str, access_token: str, query: str, variables: dict[str, Any]) -> dict[str, Any]:
    if os.environ.get("SHOPIFY_MODE", "mock") != "live" or not access_token:
        return {"data": {"mocked": True}, "variables": variables}
    url = f"https://{shop_domain}/admin/api/2026-01/graphql.json"
    req = urllib.request.Request(
        url,
        data=json.dumps({"query": query, "variables": variables}).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Shopify-Access-Token": access_token,
        },
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


def mark_order_as_paid(shop_domain: str, access_token: str, order_gid: str, note: str) -> dict[str, Any]:
    res1 = _graphql(shop_domain, access_token, ORDER_MARK_AS_PAID_MUTATION, {"input": {"id": order_gid}})
    res2 = _graphql(shop_domain, access_token, ORDER_UPDATE_MUTATION, {"input": {"id": order_gid, "note": note}})
    return {"markPaid": res1, "noteUpdate": res2}


def flag_order_overpayment(shop_domain: str, access_token: str, order_gid: str, note: str) -> dict[str, Any]:
    return _graphql(
        shop_domain,
        access_token,
        ORDER_UPDATE_MUTATION,
        {"input": {"id": order_gid, "note": note, "tags": ["codi-overpayment"]}},
    )


def emit_cloudevent_optional(event_type: str, data: dict[str, Any]) -> None:
    hub_url = os.environ.get("HUB_INGEST_URL", "").strip()
    if not hub_url:
        return
    ce = {
        "specversion": "1.0",
        "id": data.get("transactionId") or data.get("chargeId"),
        "source": "urn:pey-shopify-bounty",
        "type": event_type,
        "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "data": data,
    }
    req = urllib.request.Request(
        hub_url,
        data=json.dumps(ce).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/cloudevents+json"},
    )
    try:
        urllib.request.urlopen(req, timeout=4).close()
    except Exception:
        pass
