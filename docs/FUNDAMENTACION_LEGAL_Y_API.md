[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Fundamentación Legal, Regulatoria y Técnica de la API (`Tequio` + Bounties)

Documento de respaldo técnico-regulatorio para la defensa ante el jurado del **Hackatón México 2026** y para pruebas de campo responsables.

> **Aviso de alcance:** Este documento ofrece una orientación técnico-regulatoria de carácter estrictamente informativo basada en normativa pública mexicana y documentación técnica oficial de `pey`. **No constituye asesoría jurídica, fiscal ni dictamen legal formal.** Antes de operar a escala comercial con terceros, se recomienda validación por un abogado especialista en regulación financiera en México.

---

## Parte I — Marco Regulatorio y Jurídico Aplicable en México (2026)

### 1. Infraestructura CoDi® / DiMo® y Banxico (Circular 14/2017 y Circular 9/2026)
- **Qué es CoDi®:** Plataforma de Cobro Digital desarrollada y operada por el **Banco de México (Banxico)** sobre la infraestructura del **SPEI®** (Sistema de Pagos Electrónicos Interbancarios), regulada bajo la **Circular 14/2017** (Reglas del SPEI) y sus modificaciones. `pey` (`Koshi SA de CV`) opera como integrador y API pública sobre CoDi® y enlaces de pago, no como banco central ni institución de crédito emisora de cuenta.
- **Ventana regulatoria (Circular 9/2026):** Con plazo de entrada en vigor el **14 de diciembre de 2026**, Banxico homologa los flujos de **CoDi** y **DiMo** en todas las aplicaciones bancarias participantes para reducir la fricción de lectura QR y confirmación móvil.
- **Cómo se alinea Tequio:**
  - Tequio **no es una pasarela adquirente ni cámara de compensación**: la liquidación ocurre 100% de banco a banco a través de SPEI/CoDi vía `api.pey.mx`.
  - Tequio opera como **capa de orquestación, aviso auditivo (*La Chicharra*) y bitácora operativa (*La Libreta*)** para el comercio.

### 2. Cuenta Nivel 2 Bis (Banxico — Circular 11/2026) y Tope en UDIs
- **Fundamento operativo:** La **Circular 11/2026 de Banxico** (DOF 17 de junio de 2026, que reforma la Circular 3/2012) creó la **Cuenta Nivel 2 Bis** orientada a micronegocios y pequeños comercios, con un límite de abonos mensuales de **hasta 15,000 UDIs** totales, de las cuales **al menos 12,000 UDIs** deben provenir de la recepción de medios de pago digitales (como CoDi). Su equivalencia en pesos mexicanos (MXN) se calcula dinámicamente multiplicando dichas UDIs por el valor oficial de la UDI publicado por Banxico/DOF en diciembre de 2026 (nunca como un monto fijo estático).
- **Implementación verificable en el código:**
  - En `tequio-dapp/backend/tequio/ledger.py`, el resumen diario y mensual calcula `monthDigitalCents`, `capDigitalUdis` (`12000`), `capTotalUdis` (`15000`) y `udiValueMxn`, exponiendo una barra preventiva tanto en el mostrador (`/desktop`) como en la **App Nativa de Android**.
  - Esto evita que el comerciante rebase su tope regulatorio mensual sin darse cuenta y pierda depósitos.

### 3. Ley para Regular las Instituciones de Tecnología Financiera (LRITF — "Ley Fintech")
1. **Cero concentración o custodia de fondos (No IFPE / No Agregador):**
   - Una Institución de Fondos de Pago Electrónico (IFPE) autorizada ante CNBV capta, custodia o dispersa recursos de terceros.
   - **Tequio no concentra pagos en ninguna cuenta maestra.** Cada comercio registra su propia `PEY_API_KEY` (patrón **BYOK**, cifrada en **AWS SSM Parameter Store `SecureString`**) y su propia CLABE de 18 dígitos verificada con dígito Banxico `3-7-1` y declaración explícita de titularidad (`ownershipDeclared: true` en `tequio-dapp/backend/tequio/bank.py`).
   - El dinero va directo del banco del comprador a la cuenta CLABE del comercio.
2. **Activos Virtuales (Art. 30 LRITF y Circular 4/2019 de Banxico):**
   - Tequio **no usa criptomonedas, stablecoins ni tokens especulativos como medio de pago**, ni custodia llaves privadas de clientes.
   - El contrato `TequioRegistry.sol` en **Base Sepolia** únicamente ancla huellas criptográficas (`keccak256` con sal) como **registro probatorio de reputación y entrega**, manteniendo el flujo monetario 100% en pesos mexicanos (MXN) vía CoDi.

### 4. Protección de Datos Personales (Nueva LFPDPPP 2025) y Derechos ARCO
- **Nueva Ley Federal de Protección de Datos Personales en Posesión de los Particulares (LFPDPPP, DOF 20 de marzo de 2025; última reforma DOF 14 de noviembre de 2025):** Exige licitud, consentimiento, proporcionalidad (minimización) y seguridad técnica sobre datos personales y patrimoniales.
- **Privacidad por diseño en Tequio:**
  - **On-chain (Base Sepolia):** Cero datos personales (sin nombres, sin teléfonos, sin RFC, sin CLABEs completas y sin montos en texto plano). Solo hashes `keccak256` con sal (`tequio-dapp/contracts/contracts/TequioRegistry.sol`).
  - **En API y pantallas públicas:** Solo se exponen los **últimos 4 dígitos** de la CLABE (`clabeLast4` en `bank.py:to_public`).
  - **Pruebas de campo:** Se ejecutan exclusivamente en modo `PEY_MODE=mock` en memoria (`moto`), sin recabar datos bancarios reales ni generar cobros reales a los participantes.
  - **Cumplimiento Shopify (`bounties/pey-shopify-app/`):** Implementación obligatoria de los 3 webhooks de privacidad (`customers/data_request`, `customers/redact`, `shop/redact`) en `handlers/compliance.py`, devolviendo `401 Unauthorized` si falla `X-Shopify-Hmac-Sha256` y purgando los registros y secretos SSM de la tienda en `shop/redact`.

### 5. Valor Probatorio Operativo (Código de Comercio Arts. 89–97) y Delimitación Fiscal (SAT / CFDI)
- **Mensajes de datos (Código de Comercio):** El Título Segundo (*Del Comercio Electrónico*, Arts. 89 a 97) reconoce la validez de los mensajes de datos cuando garantizan **integridad y atribución**. Tequio conserva:
  1. Firma criptográfica del aviso bancario (`Standard Webhooks HMAC-SHA256`),
  2. Clave de rastreo SPEI (`trackingKey`) y referencia numérica (`numRef`),
  3. Prueba de entrega presencial mediante **PIN OTP de 6 dígitos**,
  4. Anclaje inmutable del hash en `TequioRegistry.sol`.
- **Delimitación fiscal expresa (SAT):** La libreta diaria y los recibos de Tequio son herramientas de **control administrativo interno** y conciliación comercial. **No emiten Comprobantes Fiscales Digitales por Internet (CFDI)** ni sustituyen las obligaciones contables o fiscales del contribuyente ante el SAT.

### 6. Cumplimiento del Reglamento del Hackatón México 2026 (`hackatonmexico.com/reglas`)
- **Sección 6 (Uso de marcas):** Los nombres públicos de los plugins/conectores evitan apropiarse de las marcas `pey` o `CoDi` como marca propia del equipo.
- **Sección 9 (Trabajo previo):** Se declara de forma transparente el prototipo `hackaton_grok_pey` únicamente como referencia conceptual. Todo el backend Python/AWS CDK, DynamoDB, Base Sepolia, Android Nativo, Escritorio y ambos Bounties fueron construidos para esta edición.
- **Sección 10 (Video obligatorio `<= 3 min`):** Mostrará un cobro real de `$0.01 MXN` de principio a fin (generación de QR → pago bancario → confirmación automática).
- **Sección 15 (Separabilidad e IP de Bounties):** `bounties/pey-wordpress-plugin/` y `bounties/pey-shopify-app/` tienen sus propios stacks AWS CDK, sus propias tablas DynamoDB y cero dependencias de código con `tequio-dapp/`. Si `pey` adquiere cualquiera de los bounties, opera 100% autónomo sin ceder la IP de Tequio.

---

## Parte II — Fundamentación Técnica de la API de `pey` (`OpenAPI 2026-10-20`)

Verificada directamente contra `https://docs.pey.mx/openapi.json` y `https://docs.pey.mx/docs/category/api-reference/`:

| Aspecto oficial de `pey` | Regla verificada | Cómo está implementado en nuestro código |
|---|---|---|
| **Base URL y Auth** | `https://api.pey.mx` con `Authorization: Bearer <PEY_API_KEY>` (sin sandbox; pruebas reales con `$0.01 MXN`) | `LivePey._req` (`tequio-dapp/backend/tequio/pey.py`) y `_http_json` en ambos bounties |
| **Generación de QR y Push** | `POST /codi/qr` (`201`) y `POST /codi/pn` (`200`); `expiration` `0` o `>= 360` s; `numRef` `^[0-9]{1,7}$` (buena práctica bancaria: distinto de `"0"`, aunque el default OpenAPI es `"0"`); `concept` máx. 40 chars | Validado con `NUM_REF_RE`, `clean_concept` y `QR_EXPIRATION_SECONDS=600` |
| **Payment Links** | `POST /payment-link/create` requiere `amount`, `successUrl`, `backUrl` (opcional `clientReferenceId`) | Soportado en `bounties/pey-wordpress-plugin/backend/services/pey_client.py` |
| **Webhooks (`Standard Webhooks`)** | Firma `HMAC-SHA256` sobre cuerpo crudo (`webhook-id`, `webhook-timestamp`, `webhook-signature`), headers en minúsculas, manejo de `isBase64Encoded` | Implementado en `stdwh.py` (Tequio) y `services/crypto.py` (WordPress y Shopify) |
| **Payload plano de webhooks** | `codi.qr.payment_received` y `codi.pn.payment_received` envían campos en la raíz + `metadata.trackingKey` | Soportado en los 3 backends con pruebas automatizadas |
| **Idempotencia y Pago Doble** | *"Un mismo QR puede pagarse más de una vez antes de expirar; cada pago envía un `transactionId` distinto"* | Escritura condicional `attribute_not_exists(PK)` en `WH#` y `TX#`; el segundo pago dispara estado `OVERPAID` / alerta de devolución |
| **Conciliación por Polling** | Vencimientos y rechazos no emiten webhook; consultar `GET /transaction/codi/qr/{id}` | Cron `reconcile.py` cada 15 s (local) / 2 min (AWS) + endpoint `/reconcile` en WordPress |
| **Límite de webhooks** | 1 API Key = 1 URL HTTPS de webhook en `portal.pey.mx` | 3 stacks separados (1 API Key por entregable) o enrutamiento por `metadata.channel` |

---

## Parte III — Matriz de Evaluabilidad (Qué puede probar el jurado hoy)

| Superficie / Entregable | Qué se evalúa | Dónde está y cómo se verifica |
|---|---|---|
| **1. Backend Core Tequio** | API Gateway v2 + 10 Lambdas Python + DynamoDB `moto`/AWS + WebSockets + `reconcile` + `relayer` | `tequio-dapp/backend/` — **46/46 pruebas `pytest`** |
| **2. Mostrador Escritorio (`16:9`)** | *La Chicharra* (QR CoDi, voz, timeline en tiempo real, PIN OTP, emparejamiento QR, `La Libreta`, modo `SIMULADO`) | `tequio-dapp/apps/desktop/dist/index.html` (`/desktop/`) |
| **3. App Nativa de Android** | Kotlin + Jetpack Compose + Material 3, `EncryptedSharedPreferences`, WebSockets en vivo, TTS `es-MX`, escáner QR, Caja Rápida, Entregar OTP, La Libreta con Nivel 2 Bis | `tequio-dapp/apps/android/` (APK compilado en `app/build/outputs/apk/debug/app-debug.apk`, pruebas unitarias en `app/src/test/`) |
| **4. Smart Contract (Base Sepolia)** | `TequioRegistry.sol` (solo hashes con sal, cero PII, cero montos públicos) | `tequio-dapp/contracts/` |
| **5. Bounty WordPress / WooCommerce** | Stack CDK separable + Lambdas Python + DynamoDB + Plugin PHP `.zip` (Checkout Clásico + Blocks + HPOS + Shortcode `[pey_codi_pay]`) | `bounties/pey-wordpress-plugin/` (`pytest + moto`, `cdk synth`, `dist/codi-woocommerce-gateway.zip`) |
| **6. Bounty Shopify App** | Stack CDK separable + Lambdas Python + DynamoDB + CloudFront propio (`/admin/` y `/pagar/shopify/`) + OAuth + Compliance GDPR (`401` HMAC) + `orderMarkAsPaid` + Thank You Extension sin `network_access` | `bounties/pey-shopify-app/` (`pytest + moto`, `cdk synth`) |

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

