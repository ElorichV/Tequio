<div align="center">
  <img src="docs/presentacion/assets/tequio-logo.png" alt="Logo Tequio" width="128" />
  <h1>Tequio — Plataforma Omnicanal CoDi® + Bounties (WordPress &amp; Shopify)</h1>
  <p><strong>Cobra con CoDi® al 0% de comisión en mostrador (App Android + PC 16:9), WooCommerce y Shopify, sobre AWS Serverless (CDK + Python Lambda + DynamoDB) e integrado con <code>api.pey.mx</code> en producción.</strong></p>

  <p>
    <img src="https://img.shields.io/badge/CoDi%C2%AE-0%25_Comisi%C3%B3n-10B981?style=for-the-badge" alt="CoDi 0% Comisión" />
    <img src="https://img.shields.io/badge/AWS_CDK-Python_3.12_%2B_DynamoDB-0F766E?style=for-the-badge" alt="AWS CDK Python DynamoDB" />
    <img src="https://img.shields.io/badge/Android-Kotlin_%2B_Jetpack_Compose-D97706?style=for-the-badge" alt="Android Kotlin" />
    <img src="https://img.shields.io/badge/Tests-53%2F53_pytest_%2B_3%2F3_CDK-16A34A?style=for-the-badge" alt="53/53 pytest" />
    <img src="https://img.shields.io/badge/Licencia-MIT-334155?style=for-the-badge" alt="Licencia MIT" />
  </p>

  <p>
    <a href="#-demo-en-vivo-aws-serverless-us-east-1">🚀 Demo en Vivo</a> ·
    <a href="#-ticket-digital-autofacturación-cfdi-40-y-evidencia-en-vivo">🧾 Ticket &amp; CFDI 4.0</a> ·
    <a href="#-app-nativa-android-descarga-directa-y-uso-en-iphone-ios">📱 Descargar APK Android</a> ·
    <a href="docs/VALIDACION_Y_CUMPLIMIENTO_ENTREGA.md">✅ Validación y Cumplimiento</a> ·
    <a href="docs/POR_QUE_TEQUIO_Y_PROBLEMATICAS.md">🎯 Por qué Tequio</a> ·
    <a href="docs/FUNDAMENTOS_ELECCION_DEL_PROYECTO.md">📊 Fundamentos y Ahorro</a> ·
    <a href="docs/FUNDAMENTACION_LEGAL_Y_API.md">⚖️ Marco Legal y API</a> ·
    <a href="#-arquitectura-y-diagramas-de-flujo">🗺️ Diagramas</a>
  </p>
</div>

---

## 🚀 Demo en Vivo (AWS Serverless `us-east-1`)

> **Fechas oficiales (`pey.build/prizes` / `hackatonmexico.com/reglas`, Hora CDMX UTC-6):**
> **Postulación:** 10 dic 2026 · **Ventana Banxico Circular 9/2026:** 14 dic 2026 · **Cierre de entregas:** 15 dic 2026 · **Resultados:** 19 dic 2026.

| Entregable | URL Pública HTTPS | Acceso / Credenciales para Jueces |
|---|---|---|
| **Tequio Core — Portal Dual (Tienda / Cliente)** | `https://d2m8oi40377nc7.cloudfront.net/` *(Dominio: `https://tequio.axellinares.dev/`)* | **Tienda:** `rosa` / PIN `123456` · **Cliente:** `cliente` / PIN `123456` *(o botón **Crear cuenta nueva**)* |
| **Tequio Core — Mostrador 16:9 (*La Chicharra*)** | `https://d2m8oi40377nc7.cloudfront.net/desktop/` | Cobro QR CoDi real (`$0.01 MXN`), voz `es-MX`, PIN OTP de 6 dígitos y botón `SIMULADO` |
| **Hub de Presentaciones e Instrucciones** | `https://d2m8oi40377nc7.cloudfront.net/presentacion/index.html` *(Dominio: `https://tequio.axellinares.dev/presentacion/index.html`)* | Acceso directo a las 4 presentaciones interactivas, credenciales y descargas en vivo |
| **Bounty 1 — WordPress / WooCommerce** | **Tienda viva:** `https://tequio-wp.s3-tastewp.com` · **API:** `https://vpxssdrwv8.execute-api.us-east-1.amazonaws.com` | Plugin `.zip` instalable: [`bounties/pey-wordpress-plugin/dist/codi-woocommerce-gateway.zip`](https://github.com/ElorichV/Tequio/releases/latest/download/codi-woocommerce-gateway.zip) · Corte Factura Global CSV: `/reports/factura-global?siteId=wp-demo&format=csv` |
| **Bounty 2 — Shopify App** | `https://d1n6vz2etr4p8i.cloudfront.net/admin/` *(Tienda: `tequio-cafe-demo.myshopify.com`)* | Página de pago CoDi: `https://d1n6vz2etr4p8i.cloudfront.net/pagar/shopify/` · Corte Factura Global CSV: `/api/reports/factura-global?shopDomain=tequio-cafe-demo.myshopify.com&format=csv` |

---

## 🧾 Ticket Digital, Autofacturación CFDI 4.0 y Evidencia en Vivo

Cada pago CoDi confirmado vía webhook firmado (`Standard Webhooks HMAC-SHA256` sobre `raw body`) emite automáticamente un **Ticket Digital de Compra** con folio único (`TQ-YYYYMMDD-XXXX`), referencia numérica, enlace directo al **CEP de Banxico** y los últimos 4 dígitos de la CLABE receptora:

- **Privacidad por diseño (LFPDPPP):** No se pide RFC ni datos fiscales en compras simples; solo se capturan si el comprador elige **"Solicitar Factura CFDI 4.0"** en la URL segura del ticket (`/tickets/{folio}?token={token}`).
- **Cero custodia de llaves CSD del SAT:** La app no almacena certificados `.key` ni timbra directamente; estructura los datos CFDI 4.0 y genera el **Corte de Factura Global** listo para el contador o PAC (`RFC: XAXX010101000`, `Nombre: PUBLICO EN GENERAL`, `RegimenFiscal: 616`, `UsoCFDI: S01`, `FormaPago: 03`, `MetodoPago: PUE`, `NoIdentificacion: <ticket_folio>`).
- **Aviso obligatorio:** Todo ticket indica explícitamente que es un comprobante digital de operación y pago CoDi verificado y **no sustituye un CFDI timbrado**.
- **Reportes de respaldo:** [01 Fuentes Primarias](docs/reportes/01-fuentes-primarias-verificadas.md) · [02 Auditoría API/AWS](docs/reportes/02-auditoria-tecnica-api-pey-aws.md) · [03 Marco Normativo/CFDI](docs/reportes/03-marco-normativo-ticket-cfdi.md) · [04 Decisiones de Producto](docs/reportes/04-decisiones-de-producto-y-arquitectura.md)

<div align="center">
  <img src="docs/presentacion/assets/evidencia-qr-codi-wordpress.png" alt="Evidencia QR Banxico CoDi en WooCommerce" width="520" />
  <br />
  <sub><em>Evidencia real en producción: QR Banxico CoDi ($0.01 MXN, Referencia 8390979) generado desde WooCommerce vía AWS Lambda + api.pey.mx.</em></sub>
</div>

---

## 📱 App Nativa Android (Descarga directa) y Uso en iPhone (iOS)

### Android (APK Nativo — Kotlin + Jetpack Compose + Material 3)
- **Descarga directa (GitHub Release v1.0.0):** [`⬇️ Descargar tequio-android.apk (13.13 MB)`](https://github.com/ElorichV/Tequio/releases/latest/download/tequio-android.apk)
- **Respaldo directo en el repositorio:** [`tequio-dapp/apps/android/releases/tequio-android.apk`](tequio-dapp/apps/android/releases/tequio-android.apk) *(haz clic en **View raw**).*
- **Instalación en celular:** abre el `.apk` en tu teléfono Android (acepta *Instalar apps desconocidas* si lo pide) o por USB con ADB:
  ```powershell
  adb install -r tequio-dapp/apps/android/releases/tequio-android.apk
  ```
- **Conexión en vivo:** dentro de la app toca **Servidor / URL**, escribe `https://tequio.axellinares.dev` (o `https://d2m8oi40377nc7.cloudfront.net`) e inicia sesión con `rosa` / PIN `123456`.

### iPhone / iOS (Web-App en Pantalla de Inicio — `$0 USD`)
Compilar un `.ipa` nativo firmado requiere macOS/Xcode y membresía Apple Developer (`$99 USD/año`). Para que cualquier usuario de iPhone pruebe Tequio **hoy sin App Store**, ambos frontends web incluyen metadatos `apple-mobile-web-app-capable`:
1. Abre `https://tequio.axellinares.dev/` (o `https://d2m8oi40377nc7.cloudfront.net/`) en **Safari** en tu iPhone.
2. Toca **Compartir** → **Agregar a pantalla de inicio** y se abrirá a pantalla completa como app instalada.

---

## 🎯 Problemáticas elegidas y Evidencia de Mercado (dic 2026)

En lugar de atacar un síntoma aislado, Tequio compila **4 dolores reales del comercio en México** respaldados por fuentes primarias oficiales (ver análisis completo en [`docs/POR_QUE_TEQUIO_Y_PROBLEMATICAS.md`](docs/POR_QUE_TEQUIO_Y_PROBLEMATICAS.md) y [`docs/FUNDAMENTOS_ELECCION_DEL_PROYECTO.md`](docs/FUNDAMENTOS_ELECCION_DEL_PROYECTO.md)):

| # | Problemática detectada | Evidencia verificada (dic 2026) | Solución en Tequio |
|---|---|---|---|
| **1** | **Efectivo dominante y fraude de "capturas falsas"** | **85.2%** de adultos (18–70 años) paga en efectivo en compras ≤ $500 MXN (ENIF 2024); CONDUSEF registró **34,325** reclamaciones por posible fraude en banca múltiple ene–may 2026 (**+18%** vs. 2025). | **La Chicharra** (voz `es-MX` + pantalla 16:9 + Android TTS) confirma **solo** tras webhook firmado `Standard Webhooks HMAC-SHA256` de `pey` + **PIN OTP de 6 dígitos**. |
| **2** | **Brecha de adopción CoDi® ante dic 2026** | **94%** de los comercios tiene smartphone pero solo **13.5%** de microempresas acepta tarjeta (FINABIEN + CONCANACO sep 2026). Circular 9/2026 homologa CoDi/DiMo (14 dic) y Circular 11/2026 crea **Cuenta Nivel 2 Bis** (`15,000` UDIs/mes ≈ `$134,712 MXN`, mín. `12,000` digitales, sin RFC). | **La Libreta** da valor desde el Día 1 (registro de efectivo en 2 toques) y calcula el tope **Nivel 2 Bis en UDIs** (`$8.980803` al 10 dic 2026) en tiempo real. |
| **3** | **Comisiones (3.5%–6%+) y abandono e-commerce** | En tickets de $45, Clip regular (`2.99% + $1 + IVA`) cuesta **6.05%** efectivo; en México **84 de 100** carritos se abandonan (`28%` por falta de método de pago, AMVO 2026). | **Plugin WooCommerce/WP** y **App Shopify** (stacks AWS CDK independientes) cobran por CoDi al **0% comisión** y consolidan en la misma libreta vía **CloudEvents 1.0**. |
| **4** | **Reputación portable sin perder privacidad** | El microcomercio necesita historial verificable sin exponer ventas, RFC ni usar cripto como pago. | Dinero 100% en MXN (BYOK directo a su CLABE, Nueva LFPDPPP 2025); relayer ancla solo hashes `keccak256` con sal en **Base Sepolia** (`TequioRegistry.sol`). |

### Ahorro anual estimado vs. tarifas oficiales dic 2026 (con IVA incluido)
- **Papelería / Centro de copias** (ticket `$45`, Clip `6.05%` efectivo): ahorra **~$19,590 MXN/año** (+15.1% utilidad neta).
- **Cafetería / Taquería** (ticket `$85`, Mercado Pago `4.06%`): ahorra **~$24,847 MXN/año** (+10.8% utilidad neta).
- **Tienda de abarrotes** (ticket `$120`, Clip `4.44%`): ahorra **~$31,932 MXN/año** (+22.2% utilidad neta).
- **E-commerce PyME WooCommerce / Shopify** (ticket `$650`, Stripe `4.71%`): ahorra **~$44,099 MXN/año** (+23.6% utilidad neta) + recuperación de carritos sin tarjeta.

---

## 🗺️ Arquitectura y Diagramas de Flujo

### 1. Ecosistema "3 Apps en 1" con Separabilidad de IP (Sección 15)

```mermaid
flowchart TB
  subgraph Base["Proyecto Principal: Tequio (tequio-dapp)"]
    AND["App Nativa Android\n(Kotlin + Jetpack Compose)"]
    DESK["Mostrador 16:9 Web\n(La Chicharra + Voz)"]
    SITE["Portal Dual Web\n(Tienda / Cliente)"]
    TAPI["TequioStack AWS\n(HTTP API v2 + WebSocket + Lambda Python + DynamoDB)"]
    AND <-->|"REST + WebSocket (<300 ms)"| TAPI
    DESK <-->|"REST + WebSocket (<300 ms)"| TAPI
    SITE --> TAPI
  end

  subgraph WP["Bounty 1 Separable (bounties/pey-wordpress-plugin)"]
    WPP["Plugin PHP WooCommerce\n(Classic + Blocks + HPOS + Shortcode)"]
    WPAPI["PeyWordPressBountyStack\n(API Gateway + 4 Lambdas Python + DynamoDB)"]
    WPP <-->|"HMAC-SHA256"| WPAPI
  end

  subgraph SHP["Bounty 2 Separable (bounties/pey-shopify-app)"]
    SHPE["Shopify Checkout + Thank You Ext.\n(/pagar/shopify/ en CloudFront propio)"]
    SHPAPI["PeyShopifyBountyStack\n(API Gateway + 5 Lambdas Python + DynamoDB)"]
    SHPE <-->|"OAuth + GraphQL orderMarkAsPaid"| SHPAPI
  end

  PEY["API de pey (api.pey.mx)\n/codi/qr · /codi/pn · /payment-link/create"]
  BANXICO["Banxico SPEI / CoDi\n(Liquidación directa a CLABE del comercio)"]
  CHAIN["Base Sepolia (TequioRegistry.sol)\nHashes keccak256 sin PII ni montos"]

  TAPI <-->|"Bearer + Standard Webhooks"| PEY
  WPAPI <-->|"Bearer + Standard Webhooks"| PEY
  SHPAPI <-->|"Bearer + Standard Webhooks"| PEY
  PEY <--> BANXICO
  WPAPI -.->|"CloudEvents 1.0 (Opcional)"| TAPI
  SHPAPI -.->|"CloudEvents 1.0 (Opcional)"| TAPI
  TAPI -->|"Relayer patrocinado"| CHAIN
```

### 2. Flujo Completo en Vivo: App Nativa Android ↔ Mostrador ↔ AWS ↔ `pey` ↔ Base Sepolia

```mermaid
sequenceDiagram
  autonumber
  actor Cajero as "Cajero (App Nativa Android)"
  participant Desk as "Mostrador 16:9 (/desktop)"
  participant AWS as "API Gateway + Lambdas + DynamoDB"
  participant Pey as "api.pey.mx (CoDi / Banxico)"
  actor Cliente as "Cliente (App Bancaria)"
  participant Chain as "Base Sepolia (Relayer)"

  Desk->>AWS: POST /api/auth/pair/start (código 8 chars, 120s)
  Cajero->>AWS: Escanea QR / POST /api/auth/pair/complete
  Cajero->>AWS: POST /api/sales ($0.01 MXN, CODI_QR)
  AWS->>Pey: POST /codi/qr (numRef 1-7 dígitos, expiration 600s)
  Pey-->>AWS: codiQrId + qrString
  AWS-->>Desk: WebSocket sale.created (muestra QR gigante)
  Cliente->>Pey: Escanea QR y autoriza transferencia SPEI/CoDi
  Pey->>AWS: POST /api/webhooks/pey (Standard Webhooks HMAC-SHA256)
  AWS->>AWS: Verifica firma + idempotencia + genera PIN OTP 6 dígitos
  AWS-->>Desk: WebSocket sale.paid -> La Chicharra canta + muestra PIN
  AWS-->>Cajero: WebSocket sale.paid -> actualiza La Libreta
  Cajero->>AWS: POST /api/sales/{id}/deliver (valida PIN OTP de 6 dígitos)
  AWS->>Chain: Cron Relayer ancla receiptHash + deliveryHash (sin PII)
```

### 3. Infraestructura Serverless AWS Free Tier (`TequioStack`)

```mermaid
flowchart LR
  User["Navegador / App Android"] -->|"HTTPS / TLS"| CF["Amazon CloudFront"]
  CF -->|"GET / y /desktop/*"| S3["Amazon S3 (Estático)"]
  CF -->|"/api/*"| HTTP["API Gateway HTTP API v2"]
  User <-->|"WSS /prod?ticket=..."| WS["API Gateway WebSocket"]

  HTTP --> L1["11 Lambdas Python 3.12 ARM64\n(auth, sales, ledger, bank, customer, webhooks, channels)"]
  WS --> L2["Lambda ws.py"]
  EB["EventBridge Cron\n(reconcile 2m / relayer 1m)"] --> L3["Lambdas reconcile.py + relayer.py"]

  L1 <--> DDB["DynamoDB Single-Table\n(TequioTable On-Demand + TTL)"]
  L2 <--> DDB
  L3 <--> DDB
  L1 --> SSM["SSM Parameter Store\n(SecureString BYOK $0/mes)"]
```

### 4. Flujos E-Commerce Separables (WordPress Bounty + Shopify Bounty)

```mermaid
flowchart LR
  subgraph WP["WordPress / WooCommerce"]
    W1["Checkout Clásico / Blocks / Shortcode"] -->|"POST /wp/v1/charges (HMAC)"| W2["Lambda charges.py"]
    W2 -->|"QR / PN / Payment Link"| P1["api.pey.mx"]
    P1 -->|"Standard Webhooks"| W3["Lambda webhooks.py"]
    W3 -->|"HMAC /wp-json/pey-codi/v1/webhook"| W4["payment_complete() o nota OVERPAID"]
  end

  subgraph SHP["Shopify (Sin requerir network_access)"]
    S1["Checkout Método Manual CoDi"] -->|"Webhook orders/create"| S2["Lambda orders_webhook.py"]
    S2 -->|"POST /codi/qr"| P2["api.pey.mx"]
    S3["Thank You Ext. -> /pagar/shopify/ (CloudFront propio)"] -->|"Polling + Push"| S4["Lambda charges.py"]
    P2 -->|"Standard Webhooks"| S5["Lambda pey_webhook.py"]
    S5 -->|"GraphQL orderMarkAsPaid / orderUpdate"| S6["Orden Paid o tag codi-overpayment"]
  end
```

---

## 📚 Documentación para Jueces (con botón de regreso al README)

| Documento | Qué demuestra | Enlace |
|---|---|---|
| **Índice Maestro de Docs** | Mapa completo de documentación técnica y de negocio | [`docs/README.md`](docs/README.md) |
| **Por qué Tequio (4 en 1)** | Justificación de las 4 problemáticas y diferenciadores | [`docs/POR_QUE_TEQUIO_Y_PROBLEMATICAS.md`](docs/POR_QUE_TEQUIO_Y_PROBLEMATICAS.md) |
| **Fundamentos de Elección** | Evidencia de mercado (ENIF, FINABIEN, CONDUSEF, AMVO) y ahorro | [`docs/FUNDAMENTOS_ELECCION_DEL_PROYECTO.md`](docs/FUNDAMENTOS_ELECCION_DEL_PROYECTO.md) |
| **Marco Legal y API `pey`** | Banxico (Circ. 9 y 11/2026), Ley Fintech, LFPDPPP 2025, OpenAPI `2026-10-20` | [`docs/FUNDAMENTACION_LEGAL_Y_API.md`](docs/FUNDAMENTACION_LEGAL_Y_API.md) |
| **Modelo DynamoDB Single-Table** | Diseño de PK/SK/GSI, modos `MERCHANT`/`CUSTOMER` e idempotencia | [`docs/MODELO_BASE_DE_DATOS_DYNAMODB.md`](docs/MODELO_BASE_DE_DATOS_DYNAMODB.md) |
| **Guía AWS Free Tier ($0 USD)** | Despliegue reproducible en `us-east-1` sin NAT Gateway ni RDS | [`docs/GUIA_DESPLIEGUE_AWS_FREE_TIER.md`](docs/GUIA_DESPLIEGUE_AWS_FREE_TIER.md) |
| **Protocolo Pruebas de Campo** | Guion de 90s y cuestionario para comercios reales | [`docs/PROTOCOLO_PRUEBAS_DE_CAMPO.md`](docs/PROTOCOLO_PRUEBAS_DE_CAMPO.md) |
| **Bounty WordPress / WooCommerce** | Arquitectura separable CDK + Python Lambda + DynamoDB + `.zip` | [`bounties/pey-wordpress-plugin/README.md`](bounties/pey-wordpress-plugin/README.md) |
| **Bounty Shopify App** | Arquitectura separable CDK + OAuth + GDPR + `orderMarkAsPaid` | [`bounties/pey-shopify-app/README.md`](bounties/pey-shopify-app/README.md) |

---

## 📂 Estructura del Repositorio

```text
Tequio/
├── README.md
├── LICENSE                               # Licencia MIT
├── .env.example                          # Plantilla sin secretos
├── .gitignore
├── tequio-dapp/                          # Proyecto Principal — Categoría General
│   ├── apps/
│   │   ├── site/                         # Sitio explicativo + Portal Dual Tienda/Cliente (/)
│   │   ├── desktop/                      # Mostrador 16:9 — La Chicharra (/desktop/)
│   │   └── android/                      # App Nativa Android (Kotlin + Jetpack Compose)
│   │       └── releases/tequio-android.apk
│   ├── backend/                          # Lambdas Python + 46 tests pytest+moto
│   ├── contracts/                        # TequioRegistry.sol + tests Hardhat (Base Sepolia)
│   ├── infra/                            # TequioStack en AWS CDK Python
│   ├── packages/shared/                  # Contratos congelados (JSON Schema, TS, ABI, tokens)
│   └── scripts/                          # local_dev_runner.py, serve_apps_local.py, estimate_aws_cost.py
├── bounties/
│   ├── pey-wordpress-plugin/             # Bounty 1 — WordPress + WooCommerce (100% separable)
│   └── pey-shopify-app/                  # Bounty 2 — Shopify App (100% separable)
└── docs/                                 # Documentación técnica, legal y presentaciones interactivas
```

---

## ⚡ Despliegue en AWS Serverless (`us-east-1`) y Pruebas Automatizadas

1. **Despliegue de los 3 stacks separables en AWS Free Tier (`us-east-1`):**
   ```powershell
   # 1. Tequio Core (HTTP API v2 + WebSocket + DynamoDB + S3/CloudFront)
   cd tequio-dapp\infra
   cdk deploy -c peyMode=live -c allowSignup=true -c allowDemoSimulation=true

   # 2. Bounty WordPress / WooCommerce (stack independiente)
   cd ..\..\bounties\pey-wordpress-plugin\infra
   cdk deploy -c peyMode=live

   # 3. Bounty Shopify App (stack independiente)
   cd ..\..\bounties\pey-shopify-app\infra
   cdk deploy -c peyMode=live -c shopifyMode=live
   ```
   *(Consulta [`docs/GUIA_DESPLIEGUE_AWS_FREE_TIER.md`](docs/GUIA_DESPLIEGUE_AWS_FREE_TIER.md) para los parámetros en AWS SSM Parameter Store).*

2. **Ejecutar las 3 suites automatizadas (`53/53 pytest + moto`):**
   ```powershell
   .\.venv\Scripts\pytest.exe -q tequio-dapp\backend\tests
   .\.venv\Scripts\pytest.exe -q bounties\pey-wordpress-plugin\backend\tests
   .\.venv\Scripts\pytest.exe -q bounties\pey-shopify-app\backend\tests
   ```

---

<div align="center">
  <sub>Construido para el <strong>Hackatón México 2026</strong> · Licencia MIT · Cero secretos, cero custodia de fondos, 100% CoDi® en MXN.</sub>
</div>
