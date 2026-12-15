"""Ticket Digital de Compra, Autofacturacion CFDI 4.0 y Corte de Factura Global."""
from __future__ import annotations

import csv
import hmac
import html
import io
import re
import secrets
from decimal import Decimal
from typing import Any

from boto3.dynamodb.conditions import Key

from . import db, ids
from .http import ApiError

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


def _mxn_str(amount_cents: int) -> str:
    return f"{Decimal(int(amount_cents)) / Decimal(100):.2f}"


def create_ticket(
    account_id: str,
    *,
    sale_id: str,
    transaction_id: str,
    num_ref: str,
    tracking_key: str | None,
    amount_cents: int,
    date_paid: str | None,
    last4_clabe: str | None = None,
    concept: str = "",
    platform: str = "tequio_android",
) -> dict[str, Any]:
    """Crea un Ticket Digital de Compra en DynamoDB de forma unica."""
    now = ids.now_ts()
    date_ymd = ids.local_date(now)
    compact = date_ymd.replace("-", "")
    folio = f"TQ-{compact}-{secrets.token_hex(2).upper()}"
    token = secrets.token_urlsafe(18)
    amount_mxn = _mxn_str(amount_cents)
    ticket_url = f"/api/tickets/{folio}?token={token}"

    item: dict[str, Any] = {
        "PK": f"TICKET#{folio}",
        "SK": "META",
        "ticket_folio": folio,
        "ticket_token": token,
        "ticket_url": ticket_url,
        "accountId": account_id,
        "platform": platform,
        "order_id": sale_id,
        "reference_id": sale_id,
        "transactionId": transaction_id,
        "numRef": num_ref,
        "trackingKey": tracking_key or "",
        "concept": concept or "Venta CoDi",
        "amount_cents": int(amount_cents),
        "amount_mxn": amount_mxn,
        "datePaid": date_paid or ids.iso(now),
        "date_ymd": date_ymd,
        "last4_clabe": last4_clabe or "",
        "cep_url": CEP_URL,
        "fiscal_status": "PUBLICO_EN_GENERAL",
        "disclaimer": DISCLAIMER,
        "createdAt": ids.iso(now),
    }
    list_item = {
        "PK": f"TICKET_LIST#{account_id}",
        "SK": f"{date_ymd}#{folio}",
        "ticket_folio": folio,
        "platform": platform,
        "order_id": sale_id,
        "transactionId": transaction_id,
        "amount_cents": int(amount_cents),
        "amount_mxn": amount_mxn,
        "concept": concept or "Venta CoDi",
        "datePaid": item["datePaid"],
        "date_ymd": date_ymd,
        "fiscal_status": "PUBLICO_EN_GENERAL",
    }
    db.table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
    db.table().put_item(Item=list_item)
    return to_public(item)


def to_public(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "ticket_folio": item["ticket_folio"],
        "ticket_url": item.get("ticket_url", ""),
        "platform": item.get("platform", "tequio_android"),
        "order_id": item.get("order_id", ""),
        "reference_id": item.get("reference_id", ""),
        "transactionId": item.get("transactionId", ""),
        "numRef": item.get("numRef", ""),
        "trackingKey": item.get("trackingKey", ""),
        "concept": item.get("concept", ""),
        "amount_mxn": item.get("amount_mxn", "0.00"),
        "datePaid": item.get("datePaid", ""),
        "last4_clabe": item.get("last4_clabe", ""),
        "cep_url": item.get("cep_url", CEP_URL),
        "fiscal_status": item.get("fiscal_status", "PUBLICO_EN_GENERAL"),
        "disclaimer": item.get("disclaimer", DISCLAIMER),
        "cfdi_request": item.get("cfdi_request"),
        "uuid_fiscal": item.get("uuid_fiscal"),
    }


def get_ticket(ticket_folio: str, token: str | None) -> dict[str, Any]:
    if not token:
        raise ApiError(403, "INVALID_TICKET_TOKEN")
    item = db.get(f"TICKET#{ticket_folio}", "META")
    if not item:
        raise ApiError(404, "TICKET_NOT_FOUND")
    if not hmac.compare_digest(str(item.get("ticket_token") or ""), str(token)):
        raise ApiError(403, "INVALID_TICKET_TOKEN")
    return to_public(item)


def render_ticket_html(ticket: dict[str, Any], token: str) -> str:
    esc = html.escape
    folio = esc(str(ticket["ticket_folio"]))
    status = esc(str(ticket["fiscal_status"]))
    amount = esc(str(ticket["amount_mxn"]))
    tx_id = esc(str(ticket["transactionId"]))
    trk = esc(str(ticket.get("trackingKey") or "N/D"))
    last4 = esc(str(ticket.get("last4_clabe") or "----"))
    date_paid = esc(str(ticket.get("datePaid") or ""))
    disclaimer = esc(str(ticket.get("disclaimer") or DISCLAIMER))
    action = esc(f"/api/tickets/{ticket['ticket_folio']}/cfdi-request?token={token}")
    return f"""<!DOCTYPE html>
<html lang="es-MX">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Ticket Digital {folio}</title>
  <style>
    body{{font-family:system-ui,sans-serif;background:#FAF7F2;color:#1C1C1E;margin:0;padding:20px}}
    .card{{max-width:520px;margin:0 auto;background:#fff;border:1px solid #E7E1D8;border-radius:16px;padding:22px}}
    .pill{{display:inline-block;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:700;background:#E6F4F1;color:#0F766E}}
    .warn{{background:#FEF3C7;color:#92400E;padding:10px 12px;border-radius:10px;font-size:12px;margin:12px 0}}
    label{{display:block;font-size:12px;font-weight:700;margin-top:10px}}
    input,select{{width:100%;padding:9px;border:1px solid #D1D5DB;border-radius:8px;box-sizing:border-box;margin-top:4px}}
    button{{width:100%;margin-top:14px;padding:11px;border:0;border-radius:8px;background:#0F766E;color:#fff;font-weight:700;cursor:pointer}}
  </style>
</head>
<body>
  <div class="card">
    <span class="pill">{status}</span>
    <h2>Ticket Digital {folio}</h2>
    <p><strong>Monto:</strong> ${amount} MXN · <strong>Fecha:</strong> {date_paid}</p>
    <p><strong>Transacción pey:</strong> <code>{tx_id}</code><br/>
       <strong>Clave rastreo SPEI:</strong> <code>{trk}</code> · <strong>CLABE terminación:</strong> •••• {last4}</p>
    <p><a href="{CEP_URL}" target="_blank" rel="noopener">Verificar en CEP de Banxico ↗</a></p>
    <div class="warn">{disclaimer}</div>
    <h3>Solicitar Factura CFDI 4.0</h3>
    <form id="cfdiForm">
      <label>RFC Receptor (12 o 13 caracteres)</label>
      <input name="rfc_receptor" maxlength="13" required placeholder="XAXX010101000" />
      <label>Nombre o Razón Social (MAYÚSCULAS, sin S.A. de C.V. según CSF)</label>
      <input name="nombre_razon_social" required placeholder="PUBLICO EN GENERAL" />
      <label>Código Postal Domicilio Fiscal (5 dígitos)</label>
      <input name="cp_domicilio_fiscal" maxlength="5" required placeholder="06600" />
      <label>Régimen Fiscal Receptor (clave SAT)</label>
      <input name="regimen_fiscal_receptor" maxlength="3" required value="616" />
      <label>Uso CFDI (clave SAT)</label>
      <input name="uso_cfdi" maxlength="4" required value="G03" />
      <button type="submit">Enviar solicitud CFDI 4.0</button>
    </form>
    <p id="cfdiMsg" style="font-size:13px;margin-top:10px;"></p>
  </div>""" + """
  <script>
    document.getElementById('cfdiForm').addEventListener('submit', function(e){
      e.preventDefault();
      var fd = new FormData(e.target);
      var body = Object.fromEntries(fd.entries());
      fetch('__ACTION__', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)})
        .then(r => r.json().then(d => ({ok:r.ok, d:d})))
        .then(res => {
          document.getElementById('cfdiMsg').textContent = res.ok
            ? 'Solicitud CFDI 4.0 registrada (' + res.d.fiscal_status + ').'
            : ('Error: ' + (res.d.error || 'VALIDACION'));
        });
    });
  </script>
</body>
</html>""".replace("__ACTION__", action)


def submit_cfdi_request(ticket_folio: str, token: str | None, body: dict[str, Any]) -> dict[str, Any]:
    if not token:
        raise ApiError(403, "INVALID_TICKET_TOKEN")
    item = db.get(f"TICKET#{ticket_folio}", "META")
    if not item:
        raise ApiError(404, "TICKET_NOT_FOUND")
    if not hmac.compare_digest(str(item.get("ticket_token") or ""), str(token)):
        raise ApiError(403, "INVALID_TICKET_TOKEN")

    rfc = str(body.get("rfc_receptor") or "").strip().upper()
    nombre = str(body.get("nombre_razon_social") or "").strip().upper()
    cp = str(body.get("cp_domicilio_fiscal") or "").strip()
    regimen = str(body.get("regimen_fiscal_receptor") or "").strip()
    uso = str(body.get("uso_cfdi") or "").strip().upper()

    if not RFC_RE.match(rfc):
        raise ApiError(400, "INVALID_RFC", "rfc_receptor debe tener 12 o 13 caracteres validos")
    if not nombre or len(nombre) > 254:
        raise ApiError(400, "INVALID_RAZON_SOCIAL")
    if not CP_RE.match(cp):
        raise ApiError(400, "INVALID_CP", "cp_domicilio_fiscal debe tener 5 digitos")
    if not REGIMEN_RE.match(regimen):
        raise ApiError(400, "INVALID_REGIMEN_FISCAL")
    if not USO_CFDI_RE.match(uso):
        raise ApiError(400, "INVALID_USO_CFDI")

    req_data = {
        "rfc_receptor": rfc,
        "nombre_razon_social": nombre,
        "cp_domicilio_fiscal": cp,
        "regimen_fiscal_receptor": regimen,
        "uso_cfdi": uso,
        "forma_pago_sat": "03",
        "metodo_pago_sat": "PUE",
        "requestedAt": ids.iso(),
    }
    db.table().update_item(
        Key={"PK": f"TICKET#{ticket_folio}", "SK": "META"},
        UpdateExpression="SET fiscal_status = :fs, cfdi_request = :req",
        ExpressionAttributeValues={":fs": "CFDI_SOLICITADO", ":req": req_data},
    )
    db.table().update_item(
        Key={"PK": f"TICKET_LIST#{item['accountId']}", "SK": f"{item['date_ymd']}#{ticket_folio}"},
        UpdateExpression="SET fiscal_status = :fs",
        ExpressionAttributeValues={":fs": "CFDI_SOLICITADO"},
    )
    updated = db.get(f"TICKET#{ticket_folio}", "META")
    return to_public(updated)


def update_cfdi_status(account_id: str, ticket_folio: str, body: dict[str, Any]) -> dict[str, Any]:
    item = db.get(f"TICKET#{ticket_folio}", "META")
    if not item or item.get("accountId") != account_id:
        raise ApiError(404, "TICKET_NOT_FOUND")
    status = str(body.get("fiscal_status") or "").strip().upper()
    if status not in FISCAL_STATES:
        raise ApiError(400, "INVALID_FISCAL_STATUS")
    uuid_fiscal = str(body.get("uuid_fiscal") or "").strip()

    expr = "SET fiscal_status = :fs"
    vals: dict[str, Any] = {":fs": status}
    if uuid_fiscal:
        expr += ", uuid_fiscal = :u"
        vals[":u"] = uuid_fiscal
    db.table().update_item(
        Key={"PK": f"TICKET#{ticket_folio}", "SK": "META"},
        UpdateExpression=expr,
        ExpressionAttributeValues=vals,
    )
    db.table().update_item(
        Key={"PK": f"TICKET_LIST#{account_id}", "SK": f"{item['date_ymd']}#{ticket_folio}"},
        UpdateExpression="SET fiscal_status = :fs",
        ExpressionAttributeValues={":fs": status},
    )
    return to_public(db.get(f"TICKET#{ticket_folio}", "META"))


def factura_global_report(account_id: str, date_from: str | None = None, date_to: str | None = None) -> dict[str, Any]:
    today = ids.local_date()
    d_from = (date_from or today[:7] + "-01").strip()
    d_to = (date_to or today).strip()

    resp = db.table().query(
        KeyConditionExpression=Key("PK").eq(f"TICKET_LIST#{account_id}")
        & Key("SK").between(f"{d_from}#", f"{d_to}#~"),
    )
    partidas: list[dict[str, Any]] = []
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
            "Descripcion": f"Venta mostrador CoDi {row['ticket_folio']}",
            "Cantidad": 1,
            "ValorUnitario": mxn,
            "Importe": mxn,
            "transactionId": row.get("transactionId", ""),
            "datePaid": row.get("datePaid", ""),
        })

    return {
        "accountId": account_id,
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
    writer = csv.writer(buf)
    writer.writerow([
        "RFC_Receptor", "Nombre_Receptor", "RegimenFiscal", "UsoCFDI", "FormaPago", "MetodoPago",
        "ClaveProdServ", "ClaveUnidad", "NoIdentificacion", "Descripcion", "Cantidad",
        "ValorUnitario", "Importe", "transactionId", "datePaid",
    ])
    g = report["cfdi_global"]
    for p in report["partidas"]:
        writer.writerow([
            g["RFC"], g["Nombre"], g["RegimenFiscal"], g["UsoCFDI"], g["FormaPago"], g["MetodoPago"],
            p["ClaveProdServ"], p["ClaveUnidad"], p["NoIdentificacion"], p["Descripcion"], p["Cantidad"],
            p["ValorUnitario"], p["Importe"], p["transactionId"], p["datePaid"],
        ])
    return buf.getvalue()
