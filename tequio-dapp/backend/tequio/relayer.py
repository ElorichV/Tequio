"""Relayer de Base Sepolia con outbox. El cobro nunca espera a la cadena: esto corre aparte y reintenta.

Calldata ABI a mano (solo bytes32/uint64), firma con eth-account solo en modo live.
"""
from __future__ import annotations

import calendar
import json
import logging
import time
import urllib.request

from boto3.dynamodb.conditions import Key

from . import config, db, events, ids, keccak, secrets_store
from .sales import _int, get_sale, merchant_id_hash, to_public

log = logging.getLogger(__name__)

CHAIN_ID = 84532
MAX_ATTEMPTS = 8
SIG_ANCHOR = "anchorReceipt(bytes32,bytes32,bytes32,bytes32,bytes32,uint64)"
SIG_DELIVERY = "confirmDelivery(bytes32,bytes32)"


def selector(signature: str) -> bytes:
    return keccak.keccak256(signature.encode())[:4]


def encode_call(signature: str, *args) -> str:
    out = selector(signature)
    for a in args:
        out += keccak.b32(a) if isinstance(a, str) else int(a).to_bytes(32, "big")
    return "0x" + out.hex()


def receipt_args(sale: dict) -> dict:
    sh = keccak.sale_hash(sale.get("channel", "POS"), sale["saleId"])
    otp = sale.get("deliveryOtp")
    reveal = keccak.otp_reveal_hash(sh, otp) if sale.get("requireOtp") and otp else None
    try:
        paid_at = calendar.timegm(time.strptime(sale["paidAt"][:19], "%Y-%m-%dT%H:%M:%S"))
    except (KeyError, TypeError, ValueError):
        paid_at = ids.now_ts()
    return {
        "saleHash": sh,
        "peyTxHash": keccak.text_hash(sale["peyTransactionId"]),
        "merchantIdHash": merchant_id_hash(sale["accountId"]),
        "amountCommitment": keccak.amount_commitment(_int(sale["amountCents"]), sale.get("amountSalt") or "0x" + "00" * 32),
        "otpCommitment": keccak.otp_commitment(reveal) if reveal else "0x" + "00" * 32,
        "otpRevealHash": reveal,
        "paidAt": paid_at,
    }


class Rpc:
    def __init__(self, urls: list[str]):
        self.urls = urls

    def call(self, method: str, params: list):
        last = None
        for url in self.urls:
            body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
            req = urllib.request.Request(url, data=body, headers={"content-type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read())
                if "error" in data:
                    raise RuntimeError(data["error"].get("message", "rpc error"))
                return data["result"]
            except Exception as exc:  # noqa: BLE001 - se intenta el RPC de respaldo
                last = exc
        raise RuntimeError(f"all rpc failed: {last}")


def _send(rpc: Rpc, private_key: str, to: str, data: str) -> str:
    from eth_account import Account  # dependencia solo del relayer live

    acct = Account.from_key(private_key)
    nonce = int(rpc.call("eth_getTransactionCount", [acct.address, "pending"]), 16)
    gas_price = int(rpc.call("eth_gasPrice", []), 16)
    gas = int(rpc.call("eth_estimateGas", [{"from": acct.address, "to": to, "data": data}]), 16)
    tx = {"chainId": CHAIN_ID, "nonce": nonce, "to": to, "data": data, "value": 0, "gas": int(gas * 1.25),
          "maxFeePerGas": gas_price * 2, "maxPriorityFeePerGas": min(gas_price, 1_000_000), "type": 2}
    signed = acct.sign_transaction(tx)
    raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
    return rpc.call("eth_sendRawTransaction", ["0x" + bytes(raw).hex().removeprefix("0x")])


def _wait_receipt(rpc: Rpc, tx_hash: str, seconds: float = 12) -> bool | None:
    end = time.time() + seconds
    while time.time() < end:
        rec = rpc.call("eth_getTransactionReceipt", [tx_hash])
        if rec:
            return int(rec.get("status", "0x0"), 16) == 1
        time.sleep(1.5)
    return None


def _update_onchain(sale: dict, fields: dict) -> None:
    names, values, sets = {}, {}, []
    for i, (k, v) in enumerate(fields.items()):
        names[f"#f{i}"] = k
        values[f":v{i}"] = v
        sets.append(f"onchain.#f{i} = :v{i}")
    db.table().update_item(Key={"PK": sale["PK"], "SK": sale["SK"]}, UpdateExpression="SET " + ", ".join(sets),
                           ExpressionAttributeNames=names, ExpressionAttributeValues=values)


def _finish(job: dict, sale: dict, event_type: str | None) -> None:
    db.table().delete_item(Key={"PK": job["PK"], "SK": job["SK"]})
    if event_type:
        events.publish(sale["accountId"], event_type, to_public(get_sale(sale["accountId"], sale["saleId"])))


def process_job(job: dict) -> str:
    sale = get_sale(job["accountId"], job["saleId"])
    if not sale:
        db.table().delete_item(Key={"PK": job["PK"], "SK": job["SK"]})
        return "MISSING_SALE"
    args = receipt_args(sale)
    simulated = bool(sale.get("simulated"))
    mode = config.relayer_mode()
    if mode == "off":
        return "OFF"
    if mode == "mock" or (simulated and not config.flag("ANCHOR_SIMULATED")):
        _update_onchain(sale, {"status": "SKIPPED_SIMULATED", "saleHash": args["saleHash"]})
        _finish(job, sale, "receipt.anchored" if job["kind"] == "RECEIPT" else "delivery.anchored")
        return "SKIPPED_SIMULATED"

    registry = config.registry_address()
    key = secrets_store.get(secrets_store.path("app", "relayer-private-key"))
    if not registry or not key:
        log.warning("relayer not configured")
        return "NOT_CONFIGURED"
    rpc = Rpc(config.rpc_urls())
    explorer = config.explorer_base()
    try:
        if job["kind"] == "RECEIPT":
            data = encode_call(SIG_ANCHOR, args["saleHash"], args["peyTxHash"], args["merchantIdHash"],
                               args["amountCommitment"], args["otpCommitment"], args["paidAt"])
            tx_hash = job.get("txHash") or _send(rpc, key, registry, data)
            ok = _wait_receipt(rpc, tx_hash)
            if ok is None:
                db.table().update_item(Key={"PK": job["PK"], "SK": job["SK"]}, UpdateExpression="SET txHash = :h",
                                       ExpressionAttributeValues={":h": tx_hash})
                return "PENDING_CONFIRMATION"
            if not ok:
                raise RuntimeError("receipt reverted")
            _update_onchain(sale, {"status": "ANCHORED", "saleHash": args["saleHash"], "receiptTxHash": tx_hash,
                                   "explorerUrl": f"{explorer}/tx/{tx_hash}"})
            db.table().update_item(Key={"PK": db.acc_pk(sale["accountId"]), "SK": "PROFILE"},
                                   UpdateExpression="ADD onchainReceipts :one", ExpressionAttributeValues={":one": 1})
            _finish(job, sale, "receipt.anchored")
            return "ANCHORED"
        if (sale.get("onchain") or {}).get("status") != "ANCHORED":
            return "WAITING_RECEIPT"
        data = encode_call(SIG_DELIVERY, args["saleHash"], args["otpRevealHash"])
        tx_hash = job.get("txHash") or _send(rpc, key, registry, data)
        ok = _wait_receipt(rpc, tx_hash)
        if ok is None:
            db.table().update_item(Key={"PK": job["PK"], "SK": job["SK"]}, UpdateExpression="SET txHash = :h",
                                   ExpressionAttributeValues={":h": tx_hash})
            return "PENDING_CONFIRMATION"
        if not ok:
            raise RuntimeError("delivery reverted")
        _update_onchain(sale, {"deliveryTxHash": tx_hash, "deliveryExplorerUrl": f"{explorer}/tx/{tx_hash}"})
        db.table().update_item(Key={"PK": db.acc_pk(sale["accountId"]), "SK": "PROFILE"},
                               UpdateExpression="ADD onchainDeliveries :one", ExpressionAttributeValues={":one": 1})
        _finish(job, sale, "delivery.anchored")
        return "ANCHORED"
    except Exception as exc:  # noqa: BLE001
        attempts = _int(job.get("attempts")) + 1
        log.warning("relay failed sale=%s kind=%s attempt=%s err=%s", sale["saleId"], job["kind"], attempts, type(exc).__name__)
        if attempts >= MAX_ATTEMPTS:
            _update_onchain(sale, {"status": "FAILED"})
            db.table().delete_item(Key={"PK": job["PK"], "SK": job["SK"]})
            return "FAILED"
        db.table().update_item(Key={"PK": job["PK"], "SK": job["SK"]}, UpdateExpression="SET attempts = :a REMOVE txHash",
                               ExpressionAttributeValues={":a": attempts})
        return "RETRY"


def run_once(limit: int = 20) -> dict:
    jobs = db.table().query(IndexName="GSI2", KeyConditionExpression=Key("GSI2PK").eq("OUTBOX"), Limit=limit).get("Items", [])
    results: dict[str, int] = {}
    for job in jobs:
        r = process_job(job)
        results[r] = results.get(r, 0) + 1
    return results
