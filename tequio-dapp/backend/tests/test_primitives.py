import json
from pathlib import Path

import pytest
from eth_hash.auto import keccak as ref_keccak
from standardwebhooks.webhooks import Webhook

from tequio import bank, keccak, pey, stdwh


def test_stdwh_matches_official_library():
    secret = stdwh.new_secret()
    body = b'{"type":"codi.qr.payment_received","amount":0.01}'
    headers = stdwh.signed_headers(secret, body)
    assert Webhook(secret).verify(body, headers)["amount"] == 0.01
    now_dt = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    official = Webhook(secret).sign(headers["webhook-id"], now_dt, body.decode())
    headers2 = {"Webhook-Id": headers["webhook-id"], "Webhook-Timestamp": str(int(now_dt.timestamp())),
                "Webhook-Signature": official}
    assert stdwh.verify(secret, body, headers2) == headers["webhook-id"]


def test_stdwh_rejects_tampered_body_and_old_timestamp():
    secret = stdwh.new_secret()
    body = b'{"a":1}'
    h = stdwh.signed_headers(secret, body)
    with pytest.raises(stdwh.WebhookVerificationError):
        stdwh.verify(secret, b'{"a":2}', h)
    old = stdwh.signed_headers(secret, body, timestamp=1_000_000)
    with pytest.raises(stdwh.WebhookVerificationError):
        stdwh.verify(secret, body, old)
    with pytest.raises(stdwh.WebhookVerificationError):
        stdwh.verify(stdwh.new_secret(), body, h)


@pytest.mark.parametrize("data", [b"", b"abc", b"x" * 135, b"x" * 136, b"x" * 300])
def test_keccak_matches_reference(data):
    assert keccak.keccak256(data) == ref_keccak(data)


def test_num_ref_and_concept_rules():
    for bad in ("", "0", "0000", "12345678", "12a"):
        with pytest.raises(ValueError):
            pey.check_num_ref(bad)
    assert pey.check_num_ref("4821") == "4821"
    assert len(pey.clean_concept("Tacos de canasta con refresco y salsa verde extra")) <= 40
    assert pey.clean_concept("<script>") == "script"
    assert pey.scalar_metadata({"a": 1, "b": {"x": 1}, "c": None}) == {"a": "1"}


def test_money_conversion():
    assert pey.cents_to_mxn(1) == 0.01
    assert pey.mxn_to_cents(0.01) == 1
    assert pey.mxn_to_cents("12.345") == 1235
    assert pey.mxn_to_cents(0.1 + 0.2) == 30


def test_clabe_checksum():
    assert bank.clabe_is_valid("032180000118359719")
    assert not bank.clabe_is_valid("032180000118359718")
    assert not bank.clabe_is_valid("12345")


def test_routes_json_matches_handlers():
    import importlib

    routes = json.loads((Path(__file__).resolve().parents[1] / "routes.json").read_text())
    for module, keys in routes.items():
        mod = importlib.import_module(f"handlers.{module}")
        assert set(mod.ROUTES) == set(keys), module
