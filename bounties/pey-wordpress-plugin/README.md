[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../../README.md)

# Pasarela Digital CoDi para WordPress & WooCommerce

Entregable **100% independiente y separable** para el **WordPress Bounty** de Hackatón México 2026 (`AWS CDK + Lambda Python 3.12 + API Gateway HTTP API v2 + DynamoDB`), cumpliendo la Sección 15 de propiedad intelectual sin mezclar código de `tequio-dapp/`.

---

## 1. Arquitectura y cómo funciona

```text
WooCommerce (Checkout Clásico / Blocks)
   │  POST /wp/v1/charges (HMAC-SHA256 X-WP-Signature)
   ▼
API Gateway HTTP API v2 ──▶ Lambda Python (charges.py) ──▶ api.pey.mx (/codi/qr | /codi/pn | /payment-link/create)
                                 │
                                 ▼
                         DynamoDB (PeyWpBountyTable)
                                 ▲
api.pey.mx (Webhook) ────▶ Lambda Python (webhooks.py) ──▶ POST /wp-json/pey-codi/v1/webhook (HMAC)
                                 │                             └─▶ $order->payment_complete($tx_id)
                                 └─▶ (Opcional) CloudEvent 1.0 a Hub externo (HUB_INGEST_URL)
```

### Características clave incluidas
- **Checkout Clásico + WooCommerce Checkout Blocks + HPOS:** Implementa `WC_Payment_Gateway`, `AbstractPaymentMethodType` (`wcBlocksRegistry` en JS vanilla sin build) y declara compatibilidad `custom_order_tables`.
- **Shortcode sin WooCommerce:** `[pey_codi_pay amount="0.01" concept="Donativo" mode="qr"]` para cualquier página de WordPress.
- **Seguridad e idempotencia:**
  - La `PEY_API_KEY` de cada tienda se guarda cifrada en **AWS SSM Parameter Store (`SecureString`)**; nunca viaja al navegador.
  - Autenticación mutua WordPress ↔ AWS con **HMAC-SHA256** y ventana anti-replay de 5 minutos.
  - Verificación **Standard Webhooks (`HMAC-SHA256`)** de `pey` e idempotencia en DynamoDB (`WH#<webhookId>`, `TX#<transactionId>`).
  - **Caso borde oficial de `pey`:** si un mismo QR se paga dos veces antes de expirar, el segundo pago se registra como `OVERPAID` y agrega una nota administrativa de alerta en la orden de WooCommerce sin duplicar inventario ni correos.

---

## 2. Pruebas en local (`pytest + moto`) y `cdk synth`

```powershell
# Correr pruebas unitarias con DynamoDB simulado en moto
cd c:\Proyectos\hackaton-mexico-2026\bounties\pey-wordpress-plugin\backend
..\..\..\.venv\Scripts\pytest.exe -v

# Validar CloudFormation con AWS CDK
cd ..\infra
..\..\..\.venv\Scripts\python.exe app.py

# Empaquetar el plugin .zip para WordPress
cd ..\scripts
..\..\..\.venv\Scripts\python.exe build_wp_zip.py
```

---

## 3. Despliegue en AWS Free Tier (`$0 USD`) e instalación en WordPress

1. **Desplegar infraestructura en AWS:**
   ```powershell
   cd c:\Proyectos\hackaton-mexico-2026\bounties\pey-wordpress-plugin\infra
   cdk deploy -c peyMode=live
   ```
   Guarda las salidas `ApiUrl` y `PeyWebhookUrl`.
2. **Registrar tu tienda WordPress:** llama a `POST <ApiUrl>/wp/v1/sites` con `siteUrl`, `bankAccountId`, `peyApiKey` y `peyWebhookSecret`. Te devuelve `siteId` y `wpSecret`.
3. **Configurar webhook en `portal.pey.mx`:** pega `<ApiUrl>/webhooks/pey/<siteId>` en el engrane de tu API Key.
4. **Instalar el plugin en WordPress:** sube `dist/codi-woocommerce-gateway.zip` en *Plugins → Añadir nuevo → Subir plugin*, actívalo y pega `ApiUrl`, `siteId` y `wpSecret` en *WooCommerce → Ajustes → Pagos → CoDi Digital*.

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../../README.md)

