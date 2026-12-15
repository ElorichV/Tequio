"""Ticket Digital de Compra, Autofacturacion CFDI 4.0 y Factura Global (Shopify Bounty)."""
from __future__ import annotations

import csv
import datetime as dt
import hmac
import html
import io
import re
import secrets
from decimal import Decimal
from typing import Any

from boto3.dynamodb.conditions import Key

from services import db
from services.http import HttpError

CEP_URL = "https://www.banxico.org.mx/cep/"
DISCLAIMER = (
    "Comprobante digital de operación y pago CoDi verificado. No sustituye un CFDI "
    "timbrado; utilice el folio de este ticket para solicitar o emitir su factura CFDI 4.0."
)
RFC_RE = re.compile(r"^[A-ZÑ&]{3,4}[0-9]{6}[A-Z0-9]{3}$")
CP_RE = re.compile(r"^[0-9]{5}$")
REGIMEN_RE = re.compile(r"^[0-9]{3}$")
USO_CFDI_RE = re.compile(r"^[A-Z0-9]{3,4}$")
FISCAL_STATES = ("PUBLICO_EN_GENERAL", "CFDI_SOLICITADO", "CFDI_EMITIDO")


def _today_ymd() -> str:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=-6))).strftime("%Y-%m-%d")


def _mxn_str(amount_cents: int) -> str:
    return f"{Decimal(int(amount_cents)) / Decimal(100):.2f}"


def create_ticket(
    shop_domain: str,
    *,
    order_id: str,
    transaction_id: str,
    num_ref: str,
    tracking_key: str,
    amount_cents: int,
    date_paid: str | int | None = None,
    last4_clabe: str = "",
    platform: str = "shopify",
) -> dict[str, Any]:
    date_ymd = _today_ymd()
    folio = f"TQ-{date_ymd.replace('-', '')}-{secrets.token_hex(2).upper()}"
    token = secrets.token_urlsafe(18)
    amount_mxn = _mxn_str(amount_cents)
    ticket_url = f"/api/tickets/{folio}?token={token}"
    now_iso = dt.datetime.now(dt.timezone.utc).isoformat()

    item = {
        "PK": f"TICKET#{folio}",
        "SK": "META",
        "ticket_folio": folio,
        "ticket_token": token,
        "ticket_url": ticket_url,
        "shopDomain": shop_domain,
        "platform": platform,
        "order_id": str(order_id),
        "reference_id": str(order_id),
        "transactionId": transaction_id,
        "numRef": str(num_ref),
        "trackingKey": tracking_key or "",
        "amount_cents": int(amount_cents),
        "amount_mxn": amount_mxn,
        "datePaid": str(date_paid or now_iso),
        "date_ymd": date_ymd,
        "last4_clabe": last4_clabe or "",
        "cep_url": CEP_URL,
        "fiscal_status": "PUBLICO_EN_GENERAL",
        "disclaimer": DISCLAIMER,
        "createdAt": now_iso,
    }
    list_item = {
        "PK": f"TICKET_LIST#{shop_domain}",
        "SK": f"{date_ymd}#{folio}",
        "ticket_folio": folio,
        "platform": platform,
        "order_id": str(order_id),
        "transactionId": transaction_id,
        "amount_cents": int(amount_cents),
        "amount_mxn": amount_mxn,
        "datePaid": item["datePaid"],
        "date_ymd": date_ymd,
        "fiscal_status": "PUBLICO_EN_GENERAL",
    }
    tbl = db.table()
    tbl.put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
    tbl.put_item(Item=list_item)
    return to_public(item)


def to_public(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "ticket_folio": item["ticket_folio"],
        "ticket_url": item.get("ticket_url", ""),
        "platform": item.get("platform", "shopify"),
        "order_id": item.get("order_id", ""),
        "reference_id": item.get("reference_id", ""),
        "transactionId": item.get("transactionId", ""),
        "numRef": item.get("numRef", ""),
        "trackingKey": item.get("trackingKey", ""),
        "amount_mxn": item.get("amount_mxn", "0.00"),
        "datePaid": item.get("datePaid", ""),
        "last4_clabe": item.get("last4_clabe", ""),
        "cep_url": item.get("cep_url", CEP_URL),
        "fiscal_status": item.get("fiscal_status", "PUBLICO_EN_GENERAL"),
        "disclaimer": item.get("disclaimer", DISCLAIMER),
        "cfdi_request": item.get("cfdi_request"),
        "uuid_fiscal": item.get("uuid_fiscal"),
    }


def _get_raw_ticket(ticket_folio: str) -> dict[str, Any]:
    resp = db.table().get_item(Key={"PK": f"TICKET#{ticket_folio}", "SK": "META"})
    item = resp.get("Item")
    if not item:
        raise HttpError(404, "TICKET_NOT_FOUND", "Ticket no encontrado")
    return item


def get_ticket(ticket_folio: str, token: str | None) -> dict[str, Any]:
    if not token:
        raise HttpError(403, "INVALID_TICKET_TOKEN", "Token requerido")
    item = _get_raw_ticket(ticket_folio)
    if not hmac.compare_digest(str(item.get("ticket_token") or ""), str(token)):
        raise HttpError(403, "INVALID_TICKET_TOKEN", "Token invalido")
    return to_public(item)


def render_ticket_html(ticket: dict[str, Any], token: str) -> str:
    esc = html.escape
    folio = esc(str(ticket["ticket_folio"]))
    status = esc(str(ticket["fiscal_status"]))
    amount = esc(str(ticket["amount_mxn"]))
    tx_id = esc(str(ticket["transactionId"]))
    trk = esc(str(ticket.get("trackingKey") or "N/D"))
    action = esc(f"/api/tickets/{ticket['ticket_folio']}/cfdi-request?token={token}")
    disclaimer = esc(str(ticket.get("disclaimer") or DISCLAIMER))
    return f"""<!DOCTYPE html><html lang="es-MX"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/><title>Ticket {folio}</title>
<style>body{{font-family:system-ui,sans-serif;background:#FAF7F2;margin:0;padding:20px}}.card{{max-width:520px;margin:0 auto;background:#fff;border:1px solid #E7E1D8;border-radius:16px;padding:22px}}
.warn{{background:#FEF3C7;color:#92400E;padding:10px;border-radius:10px;font-size:12px;margin:12px 0}}label{{display:block;font-size:12px;font-weight:700;margin-top:10px}}
input{{width:100%;padding:9px;border:1px solid #D1D5DB;border-radius:8px;box-sizing:border-box;margin-top:4px}}button{{width:100%;margin-top:14px;padding:11px;border:0;border-radius:8px;background:#0F766E;color:#fff;font-weight:700;cursor:pointer}}</style></head>
<body><div class="card"><span><strong>{status}</strong></span><h2>Ticket Digital {folio}</h2>
<p><strong>Monto:</strong> ${amount} MXN · <strong>Pedido:</strong> {esc(str(ticket['order_id']))}</p>
<p><strong>Transacción:</strong> <code>{tx_id}</code> · <strong>Rastreo SPEI:</strong> <code>{trk}</code></p>
<p><a href="{CEP_URL}" target="_blank" rel="noopener">Verificar en CEP Banxico ↗</a></p>
<div class="warn">{disclaimer}</div><h3>Solicitar Factura CFDI 4.0</h3>
<form id="f"><label>RFC Receptor</label><input name="rfc_receptor" maxlength="13" required placeholder="XAXX010101000"/>
<label>Nombre o Razón Social (MAYÚSCULAS)</label><input name="nombre_razon_social" required/>
<label>CP Domicilio Fiscal</label><input name="cp_domicilio_fiscal" maxlength="5" required/>
<label>Régimen Fiscal Receptor</label><input name="regimen_fiscal_receptor" maxlength="3" value="616" required/>
<label>Uso CFDI</label><input name="uso_cfdi" maxlength="4" value="G03" required/>
<button type="submit">Solicitar CFDI 4.0</button></form><p id="m"></p></div>
<script>document.getElementById('f').addEventListener('submit',function(e){{e.preventDefault();var b=Object.fromEntries(new FormData(e.target).entries());
fetch('{action}',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(b)}}).then(r=>r.json().then(d=>({{ok:r.ok,d}}))).then(x=>{{document.getElementById('m').textContent=x.ok?'Solicitud registrada ('+x.d.fiscal_status+')':('Error: '+(x.d.error||'VALIDACION'));}});}});</script></body></html>"""


def submit_cfdi_request(ticket_folio: str, token: str | None, body: dict[str, Any]) -> dict[str, Any]:
    if not token:
        raise HttpError(403, "INVALID_TICKET_TOKEN", "Token requerido")
    item = _get_raw_ticket(ticket_folio)
    if not hmac.compare_digest(str(item.get("ticket_token") or ""), str(token)):
        raise HttpError(403, "INVALID_TICKET_TOKEN", "Token invalido")

    rfc = str(body.get("rfc_receptor") or "").strip().upper()
    nombre = str(body.get("nombre_razon_social") or "").strip().upper()
    cp = str(body.get("cp_domicilio_fiscal") or "").strip()
    regimen = str(body.get("regimen_fiscal_receptor") or "").strip()
    uso = str(body.get("uso_cfdi") or "").strip().upper()

    if not RFC_RE.match(rfc):
        raise HttpError(400, "INVALID_RFC", "rfc_receptor invalido")
    if not nombre:
        raise HttpError(400, "INVALID_RAZON_SOCIAL", "nombre_razon_social requerido")
    if not CP_RE.match(cp):
        raise HttpError(400, "INVALID_CP", "cp_domicilio_fiscal debe tener 5 digitos")
    if not REGIMEN_RE.match(regimen):
        raise HttpError(400, "INVALID_REGIMEN_FISCAL", "regimen_fiscal_receptor invalido")
    if not USO_CFDI_RE.match(uso):
        raise HttpError(400, "INVALID_USO_CFDI", "uso_cfdi invalido")

    req_data = {
        "rfc_receptor": rfc,
        "nombre_razon_social": nombre,
        "cp_domicilio_fiscal": cp,
        "regimen_fiscal_receptor": regimen,
        "uso_cfdi": uso,
        "forma_pago_sat": "03",
        "metodo_pago_sat": "PUE",
        "requestedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    tbl = db.table()
    tbl.update_item(
        Key={"PK": f"TICKET#{ticket_folio}", "SK": "META"},
        UpdateExpression="SET fiscal_status = :fs, cfdi_request = :req",
        ExpressionAttributeValues={":fs": "CFDI_SOLICITADO", ":req": req_data},
    )
    tbl.update_item(
        Key={"PK": f"TICKET_LIST#{item['shopDomain']}", "SK": f"{item['date_ymd']}#{ticket_folio}"},
        UpdateExpression="SET fiscal_status = :fs",
        ExpressionAttributeValues={":fs": "CFDI_SOLICITADO"},
    )
    return to_public(_get_raw_ticket(ticket_folio))


def update_cfdi_status(ticket_folio: str, body: dict[str, Any]) -> dict[str, Any]:
    item = _get_raw_ticket(ticket_folio)
    status = str(body.get("fiscal_status") or "").strip().upper()
    if status not in FISCAL_STATES:
        raise HttpError(400, "INVALID_FISCAL_STATUS", "fiscal_status invalido")
    uuid_fiscal = str(body.get("uuid_fiscal") or "").strip()
    expr = "SET fiscal_status = :fs"
    vals: dict[str, Any] = {":fs": status}
    if uuid_fiscal:
        expr += ", uuid_fiscal = :u"
        vals[":u"] = uuid_fiscal
    tbl = db.table()
    tbl.update_item(Key={"PK": f"TICKET#{ticket_folio}", "SK": "META"}, UpdateExpression=expr, ExpressionAttributeValues=vals)
    tbl.update_item(
        Key={"PK": f"TICKET_LIST#{item['shopDomain']}", "SK": f"{item['date_ymd']}#{ticket_folio}"},
        UpdateExpression="SET fiscal_status = :fs",
        ExpressionAttributeValues={":fs": status},
    )
    return to_public(_get_raw_ticket(ticket_folio))


def factura_global_report(shop_domain: str, date_from: str | None = None, date_to: str | None = None) -> dict[str, Any]:
    today = _today_ymd()
    d_from = (date_from or today[:7] + "-01").strip()
    d_to = (date_to or today).strip()
    resp = db.table().query(
        KeyConditionExpression=Key("PK").eq(f"TICKET_LIST#{shop_domain}")
        & Key("SK").between(f"{d_from}#", f"{d_to}#~"),
    )
    partidas = []
    total_cents = 0
    for row in resp.get("Items", []):
        if row.get("fiscal_status", "PUBLICO_EN_GENERAL") != "PUBLICO_EN_GENERAL":
            continue
        cents = int(row.get("amount_cents") or 0)
        total_cents += cents
        mxn = row.get("amount_mxn") or _mxn_str(cents)
        partidas.append({
            "ClaveProdServ": "01010101",
            "ClaveUnidad": "ACT",
            "NoIdentificacion": row["ticket_folio"],
            "Descripcion": f"Pedido Shopify CoDi {row['ticket_folio']}",
            "Cantidad": 1,
            "ValorUnitario": mxn,
            "Importe": mxn,
            "transactionId": row.get("transactionId", ""),
            "datePaid": row.get("datePaid", ""),
        })
    return {
        "shopDomain": shop_domain,
        "from": d_from,
        "to": d_to,
        "cfdi_global": {
            "RFC": "XAXX010101000",
            "Nombre": "PUBLICO EN GENERAL",
            "RegimenFiscal": "616",
            "UsoCFDI": "S01",
            "FormaPago": "03",
            "MetodoPago": "PUE",
        },
        "total_tickets": len(partidas),
        "total_mxn": _mxn_str(total_cents),
        "partidas": partidas,
    }


def factura_global_csv(report: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["RFC_Receptor", "Nombre_Receptor", "RegimenFiscal", "UsoCFDI", "FormaPago", "MetodoPago",
                "ClaveProdServ", "ClaveUnidad", "NoIdentificacion", "Descripcion", "Cantidad", "ValorUnitario", "Importe", "transactionId", "datePaid"])
    g = report["cfdi_global"]
    for p in report["partidas"]:
        w.writerow([g["RFC"], g["Nombre"], g["RegimenFiscal"], g["UsoCFDI"], g["FormaPago"], g["MetodoPago"],
                    p["ClaveProdServ"], p["ClaveUnidad"], p["NoIdentificacion"], p["Descripcion"], p["Cantidad"], p["ValorUnitario"], p["Importe"], p["transactionId"], p["datePaid"]])
    return buf.getvalue()
