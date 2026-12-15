[⬅️ Volver al README principal](../../README.md)

# Reporte 01 — Fuentes Primarias Oficiales y Qué se Verificó

**Fecha de corte de la investigación:** 6–14 de diciembre de 2026.

> **Nota:** Este reporte lista las fuentes primarias oficiales consultadas y documenta exactamente qué se verificó en cada una. *(Nota normativa: no constituye asesoría jurídica, fiscal ni contable vinculante).*

---

## 1. Portal y Reglas del Hackatón México (`hackatonmexico.com` y `pey.build`)

- **URL:** https://hackatonmexico.com/
  - **Qué se revisó:** Calendario del Hackatón México 2026 (arranque nacional el 14 de noviembre de 2026, cierre de entregas y anuncio de ganadores conforme a convocatoria oficial), organizadores (`pey`, SpaceXAI, AI Builders México, con SEDECO CDMX y Utopía), sedes presenciales y ganadores de encuentros previos.
- **URL:** https://hackatonmexico.com/ideas
  - **Qué se revisó:** Las 20 ideas divididas en 4 ejes (negocios que cobran y entregan, servicios que se activan solos, experiencias para demo en vivo, coordinación y control) y recomendaciones operativas de confirmación en servidor y prevención de doble cumplimiento.
- **URL:** https://hackatonmexico.com/reglas
  - **Qué se revisó:** Reglas actualizadas el 4 de noviembre de 2026: definición de Demo Pública sin invitación, elegibilidad y CLABE en institución participante del SPEI, tamaños de equipo (1 a 5 personas) y congelamiento de integrantes al cierre de postulación (10 de diciembre de 2026, 23:59 Hora Oficial CDMX, UTC-6), requisito de integración funcional en ambiente productivo y declaración previa de giros sensibles (`legal@pey.mx`).
- **URL:** https://pey.build/
  - **Qué se revisó:** Portal oficial de participación, registro, postulación y entrega de proyectos.
- **URL:** https://pey.build/prizes
  - **Qué se revisó:** Estructura de premios generales y requisitos obligatorios de los bounties de Shopify y WordPress: **AWS CDK, Lambda + API Gateway en Python y DynamoDB** (cuando se guarden datos).

---

## 2. Documentación Oficial y OpenAPI de `pey` (`docs.pey.mx`)

- **URL:** https://docs.pey.mx/
  - **Qué se revisó:** Base URL productiva (`https://api.pey.mx`), autenticación `Authorization: Bearer <API_KEY>`, creación de API keys en `portal.pey.mx` y recomendaciones de prueba en producción con montos pequeños (\$0.01 MXN).
- **URL:** https://docs.pey.mx/openapi.json
  - **Qué se revisó:** Especificación OpenAPI 3.1.1 (`version: "2026-10-20"`), esquemas, validaciones, enums de error (`400`, `404`, `429`, `500`, `503`) y restricciones de campos (`amount`, `concept` máx. 40 caracteres, `expiration` `0` o mínimo `360` segundos, `numRef` `^[0-9]{1,7}$`, `metadata` escalar, `successUrl`/`backUrl` con `https://` en enlaces de pago).
- **URL:** https://docs.pey.mx/docs/category/api-reference/
  - **Qué se revisó:** Estructura de endpoints de CoDi, Cuenta bancaria, Link de pago y Transacciones.
- **URL:** https://docs.pey.mx/docs/tutorials/getting-started/create-an-api-key/
  - **Qué se revisó:** Alta de perfil, sección Finanzas (`codi` vs. `stripe`), tiempo de registro de cuenta bancaria ante Banxico (hasta 5 días hábiles), cuenta de pruebas documentada para \$0.01 MXN y vinculación de cuenta con la API Key.
- **URLs:** https://docs.pey.mx/docs/api/register-bank-account/ y https://docs.pey.mx/docs/api/get-bank-account/
  - **Qué se revisó:** Registro de CLABE de 18 dígitos (`BUSINESS` / `PERSON`), estados `PENDING`, `PROCESSING`, `ACTIVE` y `ERROR` (con `errorMessage`), y respuesta `404` (`BANK_ACCOUNT_NOT_FOUND`).
- **URL:** https://docs.pey.mx/docs/api/create-payment-link/
  - **Qué se revisó:** Creación de enlaces de pago (`amount > 0`, `successUrl` y `backUrl` obligatorios en `https://`, `hasTip`, `clientReferenceId` hasta 255 caracteres, `metadata` escalar, `isMultiplePayments`).
- **URLs:** https://docs.pey.mx/docs/webhooks/codi/qr/, https://docs.pey.mx/docs/webhooks/codi/pn/ y https://docs.pey.mx/docs/webhooks/bank-account/updated/
  - **Qué se revisó:** Payloads y campos de `codi.qr.payment_received`, `codi.pn.payment_received` y `bank.account.updated` (emitido solo al pasar a `ACTIVE`), incluyendo `transactionId`, `codiQrId`, `numRef`, `datePaid` y `metadata`.
- **URL:** https://docs.pey.mx/docs/types/metadata-response/
  - **Qué se revisó:** Campos devueltos en `metadata` de transacciones CoDi (`clabe`, `bankCode`, `accountType`, `description`, `trackingKey`, `externalMetadata`).

---

## 3. Marco Estadístico, Bancario y Jurídico Mexicano

- **ENIF 2024 (INEGI / CNBV):** https://www.inegi.org.mx/programas/enif/2024/ — Referencia estadística sobre uso de efectivo en compras de bajo monto (≤ \$500 MXN) y tenencia de cuentas de ahorro.
- **Banco de México:** https://www.banxico.org.mx/ y [Comprobante Electrónico de Pago (CEP)](https://www.banxico.org.mx/cep/) — **Circular 14/2017** (SPEI), **Circular 9/2026** (homologación/reglas de pagos digitales con referencia nacional del 14 de diciembre de 2026), **Circular 4/2019** (activos virtuales) y esquemas simplificados / **Cuenta Nivel 2 Bis** (`15,000` UDIs total / `12,000` UDIs digitales).
- **Diario Oficial de la Federación (DOF):** https://www.dof.gob.mx/ — Publicación oficial del valor de la UDI para calcular equivalencias en MXN a la fecha vigente.
- **Cámara de Diputados — Leyes Federales Vigentes:** https://www.diputados.gob.mx/LeyesBiblio/ — **LRITF** (DOF 09-03-2018, Art. 30 y delimitación de IFPE), **LFPDPPP** (minimización de datos personales y derechos ARCO), **Código de Comercio (Arts. 89–97)** (mensajes de datos y registros electrónicos) y **CFF (Arts. 29 y 29-A) / Anexo 20 / RMF** (comprobantes operativos, CFDI 4.0 y Factura Global `XAXX010101000`).

---

[⬅️ Volver al README principal](../../README.md)
