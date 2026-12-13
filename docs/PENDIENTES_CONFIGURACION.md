[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Pendientes de Configuración y Llaves (Hackatón México 2026)

Checklist de todo lo que falta por configurar en tu máquina local (`.env` ignorado por Git) y en servicios externos (`pey`, AWS, Base Sepolia, Shopify Partners y WordPress) para pasar de pruebas en local (`mock`) a producción real (`$0.01 MXN`).

> **Regla de seguridad:** Nunca subas API keys, secretos, `RELAYER_PRIVATE_KEY` ni CLABEs completas a GitHub. En local van en `.env` (copia de `.env.example`) y en AWS van en **SSM Parameter Store (`SecureString` Standard = `$0/mes`)**.

---

## 1. Para salir a probar mañana temprano con personas (Modo `mock` — 0 claves)

No necesitas ninguna API key ni cuenta de AWS para mostrar el flujo completo y recoger feedback real sin arriesgar datos personales:

- [ ] Instalar el APK nativo de Android en tu teléfono por USB (con *Depuración USB* activa):
  ```powershell
  adb install -r c:\Proyectos\hackaton-mexico-2026\tequio-dapp\apps\android\app\build\outputs\apk\debug\app-debug.apk
  ```
- [ ] Levantar el backend AWS local (`local_dev_runner.py` en `:8000`/`:8001`) y el servidor de frontends (`serve_apps_local.py` en `:3000`).
- [ ] Conectar el teléfono por USB (`adb reverse tcp:8000 tcp:8000` y `adb reverse tcp:8001 tcp:8001`) o abrir un túnel temporal (`cloudflared tunnel --url http://localhost:3000`).
- [ ] Entrar con usuario demo `rosa` / PIN `123456` y probar en vivo: **App Android ↔ Mostrador 16:9 (*La Chicharra*) ↔ PIN OTP ↔ La Libreta**.

---

## 2. Configuración en la API de `pey` (`https://api.pey.mx`)

Basado en `https://docs.pey.mx/docs/category/api-reference/`:

- [ ] **`PEY_API_KEY` (`portal.pey.mx` → Desarrollador → API Keys):**
  - *Restricción oficial:* **1 API key solo permite 1 Webhook URL**.
  - Verifica si tu cuenta te permite crear **3 API keys** (Plan A: Tequio, WordPress y Shopify por separado) o **1 API key** (Plan B: enrutamiento por `metadata.channel`).
- [ ] **`PEY_BANK_ACCOUNT_ID` (`POST /bank-account`):**
  - ID (ULID) de la cuenta cuando `codiStatus = ACTIVE`.
  - Dar de alta una CLABE nueva ante Banxico tarda hasta **5 días hábiles**; mientras tanto usa una de las **5 CLABEs pre-autorizadas** para pruebas de `$0.01 MXN`.
- [ ] **`PEY_BANK_CLABE_LAST4`:** solo los últimos 4 dígitos de la CLABE (nunca la CLABE completa en el repo).
- [ ] **`PEY_WEBHOOK_SECRET` (`whsec_...`):**
  - Se genera en `portal.pey.mx` → ícono de engrane de la API Key → **Crear Webhook**.
  - **Requiere URL HTTPS pública** (se configura justo después de hacer `cdk deploy` en AWS).
- [ ] **`QR_EXPIRATION_SECONDS`:** dejar en `600` (regla de `pey`: debe ser `0` o `>= 360`).

---

## 3. Configuración en AWS (Cuenta limpia Free Tier — `$0 USD`)

Sigue la guía completa en [`GUIA_DESPLIEGUE_AWS_FREE_TIER.md`](GUIA_DESPLIEGUE_AWS_FREE_TIER.md):

- [ ] **Blindaje de costo `$0 USD`:** crear un AWS Budget de `$1.00 USD` mensual + activar *AWS Free Tier alerts*.
- [ ] **Usuario IAM + CLI:** crear usuario IAM de despliegue (no root), instalar AWS CLI v2 y `aws-cdk`, correr `aws configure` en `us-east-1` y ejecutar `cdk bootstrap`.
- [ ] **Desplegar los 3 stacks separables (`cdk deploy`):**
  - `tequio-dapp/infra` (`TequioStack`)
  - `bounties/pey-wordpress-plugin/infra` (`PeyWordPressBountyStack`)
  - `bounties/pey-shopify-app/infra` (`PeyShopifyBountyStack`)
- [ ] **Cargar secretos en AWS SSM Parameter Store (`SecureString` Standard):**
  - Tequio:
    - `/tequio/accounts/puesto-rosa-01/pey/api-key`
    - `/tequio/accounts/puesto-rosa-01/pey/webhook-secret`
    - `/tequio/app/relayer-private-key` *(wallet exclusiva de testnet)*
  - WordPress Bounty: se guardan automáticamente al llamar `POST <ApiUrl>/wp/v1/sites`.
  - Shopify Bounty:
    - `/shopify-codi-bounty/app/shopify-api-key`
    - `/shopify-codi-bounty/app/shopify-api-secret`
    - Credenciales de `pey` por tienda vía `POST /api/shopify/v1/admin/config`.

---

## 4. Base Sepolia, Plataformas y Fechas Límite

- [ ] **Base Sepolia (testnet, chain `84532`):**
  - Crear wallet nueva exclusiva para pruebas (sin fondos reales) → `RELAYER_PRIVATE_KEY` + ETH gratis de faucet.
  - Desplegar `TequioRegistry.sol` desde `tequio-dapp/contracts/` (`npm run deploy:base-sepolia`) → guardar `TEQUIO_REGISTRY_ADDRESS`.
  - *(Opcional)* `BASESCAN_API_KEY` gratuita para verificar el contrato en BaseScan.
- [ ] **Shopify Partners (Bounty Shopify):**
  - Crear cuenta gratuita en `partners.shopify.com` y una **Development Store en MXN**.
  - Obtener `SHOPIFY_API_KEY` y `SHOPIFY_API_SECRET` y actualizar `bounties/pey-shopify-app/shopify-app/shopify.app.toml` con el dominio CloudFront de `PeyShopifyBountyStack`.
- [ ] **WordPress + WooCommerce Demo (Bounty WordPress):**
  - Instalar WordPress + WooCommerce en tu VPS / EC2 Free Tier con HTTPS (Let's Encrypt) y subir `bounties/pey-wordpress-plugin/dist/codi-woocommerce-gateway.zip`.
- [ ] **Postulación y Entrega (`pey.build`):**
  - **10 de diciembre (23:59 CDMX):** Postular **Tequio** e inscribir los Bounties de WordPress y Shopify.
  - **12 de diciembre (23:59 CDMX):** Realizar prueba real de `$0.01 MXN`, grabar video `<= 2:55` min, limpiar CLABEs de ejemplo antes de hacer público el repo y subir entrega final.

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

