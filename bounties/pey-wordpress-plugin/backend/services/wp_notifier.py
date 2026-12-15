"""Notificador firmado HMAC-SHA256 hacia WordPress + CloudEvent opcional a Hub externo."""
from __future__ import annotations

import json
import os
import time
import urllib.request
from typing import Any

from .crypto import sign_wp_payload


def notify_wordpress(*, webhook_url: str, wp_secret: str, payload: dict[str, Any]) -> bool:
    if not webhook_url or webhook_url.startswith("mock://"):
        return True
    body = json.dumps(payload, ensure_ascii=False)
    ts = int(time.time())
    sig = sign_wp_payload(wp_secret, ts, body)
    req = urllib.request.Request(
        webhook_url,
        data=body.encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-WP-Timestamp": str(ts),
            "X-WP-Signature": sig,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


def emit_cloudevent_optional(event_type: str, data: dict[str, Any]) -> None:
    hub_url = os.environ.get("HUB_INGEST_URL", "").strip()
    if not hub_url:
        return
    ce = {
        "specversion": "1.0",
        "id": data.get("transactionId") or data.get("chargeId"),
        "source": "urn:pey-wp-bounty",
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
