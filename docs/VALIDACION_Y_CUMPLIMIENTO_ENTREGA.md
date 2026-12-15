[⬅️ Volver al README principal](../README.md)

# Documento de Validación y Cumplimiento para Entrega (`docs/VALIDACION_Y_CUMPLIMIENTO_ENTREGA.md`)

> **Aviso de referencia normativa y fiscal (sin asesoría legal ni contable vinculante):** Este documento sintetiza la fundamentación técnica, estadística, bancaria y fiscal de **Tequio** (`tequio-dapp/`, `bounties/pey-wordpress-plugin/`, `bounties/pey-shopify-app/`) para su validación y publicación en el repositorio `ElorichV/Tequio`. No constituye asesoría jurídica, fiscal ni contable vinculante.

---

## 1. Fuentes Primarias y Marco de Referencia

* **Hackatón México (`hackatonmexico.com` / `pey.build`):**
  * [Hackatón México](https://hackatonmexico.com/)
  * [20 Ideas para Construir con Pey](https://hackatonmexico.com/ideas)
  * [Reglas del Hackatón México (actualizadas el 4 de noviembre de 2026)](https://hackatonmexico.com/reglas)
  * [Portal de participación — pey.build](https://pey.build/)
  * [Premios y Bounties — pey.build/prizes](https://pey.build/prizes) *(exige AWS CDK, Lambda + API Gateway en Python y DynamoDB cuando se guarden datos en los bounties de WordPress y Shopify).*
* **Documentación y Especificación OpenAPI de `pey` (`docs.pey.mx`):**
  * [Documentación oficial de `pey`](https://docs.pey.mx/)
  * [Especificación OpenAPI 3.1.1 (`version: 2026-10-20`)](https://docs.pey.mx/openapi.json)
  * [Referencia de la API REST](https://docs.pey.mx/docs/category/api-reference/)
  * [Crear una API key / Pruebas en producción](https://docs.pey.mx/docs/tutorials/getting-started/create-an-api-key/)
  * [Registrar cuenta bancaria (`POST /bank-account`)](https://docs.pey.mx/docs/api/register-bank-account/)
  * [Consultar cuenta bancaria (`GET /bank-account/:id`)](https://docs.pey.mx/docs/api/get-bank-account/)
  * [Crear link de pago (`POST /payment-link/create`)](https://docs.pey.mx/docs/api/create-payment-link/)
  * [Webhook CoDi QR (`codi.qr.payment_received`)](https://docs.pey.mx/docs/webhooks/codi/qr/)
  * [Webhook CoDi Notificación Push (`codi.pn.payment_received`)](https://docs.pey.mx/docs/webhooks/codi/pn/)
  * [Webhook Cuenta Bancaria Actualizada (`bank.account.updated`)](https://docs.pey.mx/docs/webhooks/bank-account/updated/)
  * [Respuesta de metadata (`metadata.clabe`, `bankCode`, `trackingKey`, `externalMetadata`)](https://docs.pey.mx/docs/types/metadata-response/)
* **Estadística, Banca y Marco Jurídico en México:**
  * [INEGI / CNBV — ENIF 2024](https://www.inegi.org.mx/programas/enif/2024/): referencia estadística sobre el uso frecuente del efectivo en compras de monto bajo (≤ \$500 MXN) y tenencia de cuentas de ahorro.
  * [Banco de México](https://www.banxico.org.mx/) y [Comprobante Electrónico de Pago (CEP)](https://www.banxico.org.mx/cep/): **Circular 14/2017** (SPEI), **Circular 9/2026** (homologación/reglas de pagos digitales con referencia nacional del 14 de diciembre de 2026), **Circular 4/2019** (activos virtuales) y esquemas simplificados / **Cuenta Nivel 2 Bis** (límites expresados en UDIs: `15,000 UDIs` total y `12,000 UDIs` digitales).
  * [Diario Oficial de la Federación (DOF)](https://www.dof.gob.mx/): publicación oficial del valor diario de la **UDI** (anclar siempre a la cotización vigente del DOF/Banxico para calcular equivalencias en MXN).
  * [Cámara de Diputados — Leyes Federales Vigentes](https://www.diputados.gob.mx/LeyesBiblio/): **LRITF** (DOF 09-03-2018, incluyendo Art. 30 sobre activos virtuales y delimitación de IFPE cuando no hay custodia de fondos en billetera propia), **LFPDPPP** (minimización de datos personales y derechos ARCO), **Código de Comercio (Arts. 89–97)** (mensajes de datos y registros electrónicos) y **CFF (Arts. 29 y 29-A) / Anexo 20 / RMF** para comprobantes operativos, **CFDI 4.0** y **Factura Global (`XAXX010101000`, Régimen `616`, Uso `S01`, FormaPago `03` Transferencia)**.

---

## 2. Checklist de Validación para la Entrega en GitHub

### A. Integración Productiva con `https://api.pey.mx`
- [x] Cobros creados en `https://api.pey.mx` con `Authorization: Bearer <PEY_API_KEY>`, enviando siempre `numRef` numérico de 1 a 7 dígitos (`^[0-9]{1,7}$`), `expiration` `0` o `>= 360` segundos, `concept` ≤ 40 caracteres y `metadata` exclusivamente escalar (sin objetos anidados ni arrays). *(Validado en vivo generando QR Banxico CoDi real con referencia `8390979` en WooCommerce).*
- [x] Verificación criptográfica de firma de **Standard Webhooks** sobre el **`raw body`** antes de parsear JSON; rechazo de firmas inválidas o timestamps fuera de tolerancia (`401`/`400`). *(Cubierto por `pytest` en Core, WordPress y Shopify).*
- [x] **Idempotencia atómica** por `transactionId` en DynamoDB (`ConditionExpression="attribute_not_exists(pk)"` / `attribute_not_exists(PK)`) para que reintentos de webhook o múltiples pagos sobre un mismo QR no expirado no dupliquen el cumplimiento de la orden. *(Cubierto por `pytest`).*
- [x] Conciliación basada **siempre en IDs** (`transactionId`, `codiQrId`, `paymentLinkId`, `metadata`), nunca en el texto de `concept`.
- [x] Fallback de consulta de estado de transacción (`GET /transaction/codi/qr/{id}` y equivalentes de `docs.pey.mx`) cuando un webhook no llegue de inmediato.

### B. Bounties de WordPress y Shopify (`bounties/pey-wordpress-plugin/` y `bounties/pey-shopify-app/`)
- [x] Infraestructura definida con **AWS CDK**, APIs/webhooks en **Lambda + API Gateway (Python 3.12)** y persistencia en **DynamoDB** (stacks `PeyWordPressBountyStack` y `PeyShopifyBountyStack` desplegados en `us-east-1`).
- [x] Emisión automática de **Ticket Digital** al confirmarse el pago de la orden en WooCommerce o Shopify, guardando referencia/URL del ticket y estado fiscal.
- [x] `cdk synth` y pruebas unitarias (`pytest` — **53/53** en total: 47 Core + 3 WordPress + 3 Shopify) ejecutadas sin errores.

### C. App Nativa de Android (`tequio-dapp/apps/android/`)
- [x] Cero `PEY_API_KEY` ni secretos hardcodeados en código fuente, Gradle, `local.properties` ni recursos del APK.
- [x] Selector de `bankAccountId` en estado `ACTIVE`, badge de estado `PENDING` (hasta 5 días hábiles ante Banxico para cuentas nuevas) y visualización de **solo los últimos 4 dígitos** de CLABE en interfaz.
- [x] Estados explícitos (`PENDING`, `PAID`, `EXPIRED`/`ERROR`) verificados por servidor, pantalla de Ticket Digital + QR de autofacturación y exportación de Factura Global en `LedgerScreen.kt`.
- [ ] Recompilación local `./gradlew assembleDebug` tras la última actualización de UI *(el host Windows de despliegue no cuenta con Android SDK instalado; el APK funcional precompilado se encuentra publicado en [Releases v1.0.0](https://github.com/ElorichV/Tequio/releases/latest/download/tequio-android.apk)).*

### D. Ticket Digital, Flujo CFDI 4.0 y Factura Global (`XAXX010101000`)
- [x] Todo pago confirmado emite un **Ticket Digital** con `ticket_folio`, `ticket_token`, `transactionId`, `trackingKey`/enlace a **CEP Banxico**, estado fiscal (`PUBLICO_EN_GENERAL` / `CFDI_SOLICITADO` / `CFDI_EMITIDO`) y el aviso explícito de que **no sustituye un CFDI timbrado** ni constituye asesoría legal/fiscal.
- [x] Captura opcional de datos **CFDI 4.0** (RFC, Nombre/Razón Social en mayúsculas, CP de 5 dígitos, Régimen Fiscal, Uso de CFDI) sin almacenar llaves CSD `.key` del SAT, y exportación de corte CSV/JSON para **Factura Global (`XAXX010101000`, Régimen `616`, Uso `S01`, FormaPago `03` Transferencia)** con desglose por ticket (`NoIdentificacion`).

### E. Reglas de Entrega y Visibilidad
- [x] Demo pública accesible **sin invitación** en AWS CloudFront (`https://d2m8oi40377nc7.cloudfront.net/`, `https://d1n6vz2etr4p8i.cloudfront.net/admin/`, `https://tequio-wp.s3-tastewp.com`) y código auditable sin secretos expuestos (`hackatonmexico.com/reglas`, Sec. 2 y 6).

---

## 3. Comandos de Verificación Local antes de Commit / Push

```bash
git status
python -m pytest tequio-dapp/backend/tests
python -m pytest bounties/pey-wordpress-plugin/backend/tests/test_wp_bounty.py
python -m pytest bounties/pey-shopify-app/backend/tests/test_shopify_bounty.py
cdk synth --all
cd tequio-dapp/apps/android && ./gradlew assembleDebug
```

---

## 4. Reportes Técnicos y Normativos de Respaldo

- [Reporte 01 — Fuentes Primarias Oficiales y Qué se Revisó](reportes/01-fuentes-primarias-verificadas.md)
- [Reporte 02 — Auditoría Técnica de `api.pey.mx`, Webhooks y Bounties en AWS](reportes/02-auditoria-tecnica-api-pey-aws.md)
- [Reporte 03 — Marco Normativo Mexicano, Ticket Digital y Flujo SAT (CFDI 4.0 + Factura Global)](reportes/03-marco-normativo-ticket-cfdi.md)
- [Reporte 04 — Decisiones de Producto y Arquitectura (Multi-CLABE, Roles y QR)](reportes/04-decisiones-de-producto-y-arquitectura.md)

---

[⬅️ Volver al README principal](../README.md)
