[⬅️ Volver al README principal](../../README.md)

# Reporte 02 — Auditoría Técnica de `api.pey.mx`, Webhooks y Bounties en AWS

**Objetivo:** Documentar los hallazgos técnicos contra https://docs.pey.mx/openapi.json (`version: "2026-10-20"`) y los requisitos de https://pey.build/prizes (**AWS CDK + Lambda Python + DynamoDB**).

---

## 1. Reglas Críticas de Endpoints de `https://api.pey.mx`

- **Autenticación:** `Authorization: Bearer <PEY_API_KEY>` (siempre en backend/Lambda; nunca en Android, plugins frontend ni repositorios).
- **`POST /codi/qr`:**
  - `amount`: `>= 0` (`0` permite capturar monto al escanear).
  - `concept`: máximo 40 caracteres; puede ser saneado por el riel, por lo que **nunca** debe usarse como clave de conciliación.
  - `expiration`: `0` (sin expiración) o mínimo `360` segundos (6 minutos); un QR no expirado puede pagarse más de una vez generando un `transactionId` distinto por cada pago.
  - `numRef`: patrón `^[0-9]{1,7}$` (1 a 7 dígitos). Enviar siempre un `numRef` numérico válido para evitar rechazos bancarios.
  - `generateImage`: `false` por defecto; generar el QR en el cliente a partir de `qrString` reduce latencia.
  - `bankAccountId`: ULID de cuenta con `codiStatus: ACTIVE` (si se especifica).
  - `metadata`: máximo 50 pares; clave ≤ 40 caracteres; valores escalares (`string`, `number`, `boolean`, `null`) ≤ 500 caracteres; sin objetos anidados ni arrays.
- **`POST /codi/pn`:** Envía notificación push CoDi; requiere `amount`, `concept` (≤ 40 caracteres) y `numRef` (`^[0-9]{1,7}$`); manejar expiración/rechazo sin bloquear duplicados.
- **`POST /payment-link/create`:** Requiere `amount > 0`, `successUrl` y `backUrl` con esquema `https://`, `hasTip` (`boolean`), `clientReferenceId` (≤ 255 caracteres), `metadata` escalar e `isMultiplePayments` (`boolean`).
- **`POST /bank-account` y `GET /bank-account/:id`:** Alta de CLABE de 18 dígitos (`BUSINESS` / `PERSON`); estados `PENDING`, `PROCESSING`, `ACTIVE` (hasta 5 días hábiles ante Banxico) y `ERROR` (`errorMessage`); devuelve `404` (`BANK_ACCOUNT_NOT_FOUND`) si no existe o no pertenece a la API Key.

---

## 2. Webhooks (`Standard Webhooks`) e Idempotencia

- **Eventos:** `codi.qr.payment_received`, `codi.pn.payment_received`, `payment_link.status_updated` y `bank.account.updated` (este último solo en transición a `ACTIVE`).
- **Firma:** Verificar firma de **Standard Webhooks** sobre los **bytes crudos (`raw body`)** antes de parsear JSON; rechazar firmas inválidas o timestamps fuera de tolerancia (`401`/`400`).
- **Idempotencia:** Persistir clave única por `transactionId` (o identificador del evento) con escritura condicional atómica (`ConditionExpression="attribute_not_exists(pk)"` / `attribute_not_exists(PK)` en DynamoDB) para responder `200 OK` sin cumplir dos veces una orden ante reintentos o múltiples pagos sobre un QR no expirado.
- **Aclaración de `metadata`:** `metadata.clabe` y `metadata.bankCode` en pagos CoDi reales corresponden a la cuenta del **pagador**; `metadata.trackingKey` sirve para rastreo de Banxico y `metadata.externalMetadata` conserva los metadatos enviados al crear el cobro.

---

## 3. Requisitos de Elegibilidad para Bounties (`pey.build/prizes`)

- **WordPress Bounty (`bounties/pey-wordpress-plugin/`)** y **Shopify Bounty (`bounties/pey-shopify-app/`):** Deben apoyarse en **AWS CDK** para la infraestructura, **AWS Lambda + API Gateway en Python** para los endpoints/webhooks y **DynamoDB** para la persistencia cuando se guarden datos.

---

[⬅️ Volver al README principal](../../README.md)
