[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Referencia verificada de la API de pey (`docs.pey.mx`)

Fuente verificada el 3 de diciembre de 2026 desde `https://docs.pey.mx/docs/category/api-reference/` y subpáginas de webhooks y tutoriales.

---

## 1. Base URL y Autenticación

- **Producción:** `https://api.pey.mx`
- **Entorno de pruebas:** No existe sandbox separado todavía; `pey` recomienda probar directo en producción con montos de **`$0.01 MXN`** (no reembolsables por Banxico).
- **Autenticación:** `Authorization: Bearer <PEY_API_KEY>`
- **Versión documentada:** `2026-10-20`

---

## 2. Endpoints oficiales detectados

| Método | Ruta | Propósito | Página oficial |
|---|---|---|---|
| `POST` | `/codi/qr` | Crea un QR CoDi a través de Banxico (devuelve `201`) | `/docs/api/create-qr/` |
| `POST` | `/codi/pn` | Envía notificación push CoDi al celular del pagador | `/docs/api/create-push-notification/` |
| `POST` | `/payment-link/create` | Crea un link de pago con URLs de éxito/cancelación | `/docs/api/create-payment-link/` |
| `GET` / `PUT` | `/payment-link/...` | Consultar / actualizar link de pago | `/docs/api/get-payment-link/`, `/docs/api/update-payment-link/` |
| `POST` | `/bank-account` | Registra una CLABE bajo tu API key (`codiStatus: PENDING` → `ACTIVE` en hasta 5 días hábiles) | `/docs/api/register-bank-account/` |
| `GET` | `/bank-account/...` | Consulta estado de la cuenta bancaria (`PENDING`, `PROCESSING`, `ACTIVE`, `ERROR`) | `/docs/api/get-bank-account/` |
| `GET` | `/transaction/:id` | Consulta detalles de una transacción (solo de tu API key) | `/docs/api/get-transaction/` |
| `GET` | `/transaction/...` (QR) | Consulta transacciones de un QR CoDi (un QR no es una transacción) | `/docs/api/get-co-di-qr-transactions/` |
| `GET` | Transacciones por API Key / Cuenta | Listados de transacciones por API Key o por cuenta bancaria | `/docs/api/get-api-key-transactions/`, `/docs/api/get-bank-account-transactions/` |

> **Nota para Devin:** Inspeccionar los schemas OpenAPI completos (campos exactos del body y response de cada endpoint) al expandir `/docs/api/*` y `/docs/types/*` en tu investigación.

---

## 3. Cómo se obtienen `PEY_WEBHOOK_SECRET` y `bankAccountId` / CLABE

### A. `PEY_WEBHOOK_SECRET`
- **No se entrega automáticamente al crear la API key.**
- Se genera en `portal.pey.mx` → sección **Desarrollador** → ícono de **engrane** de la API key → pegar la URL HTTPS pública del webhook → clic en **"Crear Webhook"**.
- **Regla crítica:** **Una API key solo puede tener UN webhook.**
  - *Implicación arquitectónica:* Si operamos 3 proyectos/entregables (Tequio + WordPress Bounty + Shopify Bounty), debemos usar **una API key por entregable** (recomendado para aislar los bounties por Sección 15) o un webhook router en desarrollo.
- Los intentos y logs de entrega se consultan en el engrane → **"Webhook Logs"**.

### B. `bankAccountId` y CLABEs pre-autorizadas
- Al registrar una CLABE nueva con `POST /bank-account` (o desde `portal.pey.mx`), tarda hasta **5 días hábiles** en pasar de `PENDING` a `ACTIVE` ante Banxico.
- Cuando está `ACTIVE`, se envía su `id` (ULID) como `bankAccountId` al crear QRs o notificaciones push CoDi.
- **CLABEs pre-autorizadas para pruebas inmediatas (`$0.01 MXN`, Cursor Hackatón México):**
  - Ramón Orraca: `**************5713` (BBVA)
  - Santiago Tena: `**************6252` (BBVA)
  - Adrian Soto: `**************6217` (Santander)
  - Miriam Nava: `**************2429` (BBVA)
  - David Perez: `**************0385` (Banco Azteca)

---

## 4. Webhooks oficiales (Standard Webhooks + Python + AWS Lambda)

`pey` usa **Standard Webhooks** y publica en su propia documentación un ejemplo oficial en **Python + AWS Lambda + API Gateway** usando `standardwebhooks`:

```python
import json
import os
from standardwebhooks.webhooks import Webhook

def handler(event, context):
    headers = event.get("headers") or {}
    webhook_id = headers.get("webhook-id") or headers.get("Webhook-Id")
    raw_body = event["body"]  # Pasar string crudo sin parsear a verify()

    wh = Webhook(os.environ["PEY_WEBHOOK_SECRET"])
    wh.verify(raw_body, headers)  # Lanza excepción si la firma HMAC no coincide

    payload = json.loads(raw_body)
    # Deduplicar por webhook_id y transactionId en DynamoDB
    return {"statusCode": 200, "body": json.dumps({"ok": True})}
```

### Eventos de webhook verificados

1. **`codi.qr.payment_received`** (`/docs/webhooks/codi/qr/`):
   ```json
   {
     "amount": 150,
     "apiKeyId": "01M3QMMR6X9CBVDY1SF3G8QWNW",
     "bankAccountId": "01JBAVWE4NS5TGXHWGMX3KH23Q",
     "codiQrId": "35a13c183a",
     "concept": "(dev) Order 345",
     "datePaid": 1790724818,
     "metadata": {
       "clabe": "000000000000000000",
       "bankCode": 40012,
       "accountType": 40,
       "description": "(dev) Order 345",
       "trackingKey": "0192191042",
       "externalMetadata": { "orderId": "12345" }
     },
     "numRef": "34567",
     "transactionId": "01M3QR8H0RH0XBCKYYD242YXNV",
     "type": "codi.qr.payment_received"
   }
   ```
   > **Caso borde oficial documentado:** *"Cualquier QR, con o sin `amount`, se puede pagar más de una vez mientras no haya expirado. Cada pago envía su propio evento con un `transactionId` distinto."*
   > Hay que manejar tanto idempotencia (`webhook-id` / `transactionId`) como **pagos múltiples/duplicados sobre un mismo `codiQrId`** (especialmente en e-commerce WordPress/Shopify).

2. **`payment_link.status_updated`** (`/docs/webhooks/payment-link/status-update/`):
   - Campos: `apiKeyId`, `type`, `paymentLinkId`, `status` (`PROCESSING` | `PARTIAL` | `PAID`), `clientReferenceId`, `remainingAmount`, `transactions[]` (`transactionId`, `paymentMethod`, `datePaid`, `amount`, `amountBreakdown`, `applicationFee`, `metadata.externalMetadata`).
   - Muy relevante para evaluar si los bounties de WordPress/Shopify soportan **ambos flujos**: QR/Push CoDi embebido + Payment Link con redirección.

3. **`bank.account.updated`** (`/docs/webhooks/bank-account/updated/`):
   - Solo se envía cuando una cuenta pasa a `ACTIVE` (`type`, `bankAccountId`, `name`, `ownerType`, `ownerId`, `taxId`, `codiStatus`, `clabe`, `entity`).

---

## 5. Hallazgos operativos reales de producción (a respetar en todo el código)

1. Enviar siempre `numRef` numérico válido (1–7 dígitos) en `POST /codi/qr` y `POST /codi/pn`.
2. Correlacionar órdenes por `codiQrId` / `paymentLinkId` / `externalMetadata` / `clientReferenceId`, nunca confiando en el texto libre de `concept`.
3. Implementar **polling de conciliación** (`GET /transaction/codi/qr/:id` o `GET /payment-link/:id`) porque los vencimientos y rechazos no disparan webhook.
4. En API Gateway (HTTP API v2 o REST API v1), normalizar headers en minúsculas antes de pasarlos a `Standard Webhooks` (`webhook-id`, `webhook-timestamp`, `webhook-signature`) y asegurar que `raw_body` no sea alterado (manejar `isBase64Encoded` si aplica).

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

