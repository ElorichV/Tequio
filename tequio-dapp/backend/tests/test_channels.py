import hashlib
import json
import uuid

from handlers import channel_ingest as h_ch
from handlers import ledger as h_ledger
from tequio import stdwh
from tests.conftest import api


def cloud_event(source, tx, amount=1, kind="com.tequio.channel.payment.confirmed", channel="WORDPRESS", over=False):
    return {"specversion": "1.0", "type": kind, "source": source, "id": str(uuid.uuid4()), "time": "2026-12-10T18:00:00Z",
            "datacontenttype": "application/json",
            "data": {"channel": channel, "externalOrderRef": "sha256:" + hashlib.sha256(b"order-1").hexdigest(),
                     "amountCents": amount, "currency": "MXN", "peyTransactionId": tx, "codiQrId": "qr-1",
                     "paidAt": "2026-12-10T18:00:00Z", "isOverpayment": over}}


def connect(token, kind="WORDPRESS", source="wordpress://tienda.example.mx"):
    status, ch = api(h_ch, "POST", "/api/channels", token=token, body={"type": kind, "displayName": "Tienda", "source": source})
    assert status == 201, ch
    return ch


def send(ch, ce, secret=None):
    raw = json.dumps(ce)
    hdrs = stdwh.signed_headers(secret or ch["ingestSecret"], raw)
    return api(h_ch, "POST", "/api/channels/ingest/{channelId}", raw=raw, headers=hdrs, path_params={"channelId": ch["channelId"]})


def test_wordpress_event_lands_in_ledger_once(owner):
    tok = owner["sessionToken"]
    ch = connect(tok)
    assert ch["ingestSecret"].startswith("whsec_") and ch["ingestUrl"].endswith(ch["channelId"])
    ce = cloud_event("wordpress://tienda.example.mx", "tx-wp-1", 2500)
    assert send(ch, ce)[1]["result"] == "RECORDED"
    assert send(ch, ce)[1]["duplicate"] is True  # mismo pago, otra entrega
    _, s = api(h_ledger, "GET", "/api/ledger/summary", token=tok)
    assert s["byChannel"]["WORDPRESS"] == {"codiCents": 2500, "count": 1}
    assert s["byChannel"]["POS"]["count"] == 0 and s["codiTotalCents"] == 2500


def test_shopify_overpayment_creates_alert(owner):
    tok = owner["sessionToken"]
    ch = connect(tok, "SHOPIFY", "shopify://mi-tienda.myshopify.com")
    ce = cloud_event("shopify://mi-tienda.myshopify.com", "tx-sh-2", 100,
                     kind="com.tequio.channel.payment.overpayment_detected", channel="SHOPIFY", over=True)
    assert send(ch, ce)[1]["result"] == "RECORDED"
    _, alerts = api(h_ledger, "GET", "/api/ledger/alerts", token=tok)
    assert alerts[0]["channel"] == "SHOPIFY" and alerts[0]["reason"] == "OVERPAYMENT"


def test_ingest_rejects_bad_signature_source_and_payload(owner):
    ch = connect(owner["sessionToken"])
    good = cloud_event("wordpress://tienda.example.mx", "tx-wp-3")
    assert send(ch, good, secret=stdwh.new_secret())[0] == 401
    assert send(ch, cloud_event("wordpress://otra.example.mx", "tx-wp-4"))[0] == 403
    bad = cloud_event("wordpress://tienda.example.mx", "tx-wp-5")
    bad["data"]["externalOrderRef"] = "pedido 123 de Juan"
    assert send(ch, bad)[0] == 400
    assert api(h_ch, "POST", "/api/channels/ingest/{channelId}", raw="{}", headers={},
               path_params={"channelId": "wp-000000000000"})[0] == 404


def test_cashier_cannot_create_channels(owner):
    from handlers import auth as h_auth

    _, pair = api(h_auth, "POST", "/api/auth/pair/start", token=owner["sessionToken"], body={"role": "CASHIER"})
    _, cashier = api(h_auth, "POST", "/api/auth/pair/complete", body={"pairCode": pair["pairCode"]})
    status, _ = api(h_ch, "POST", "/api/channels", token=cashier["sessionToken"],
                    body={"type": "WORDPRESS", "displayName": "x", "source": "wordpress://a.example.mx"})
    assert status == 403
