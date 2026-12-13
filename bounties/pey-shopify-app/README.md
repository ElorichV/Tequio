[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../../README.md)

# Conector Digital CoDi para Shopify

Entregable **100% independiente y separable** para el **Shopify Bounty** de Hackatón México 2026 (`AWS CDK + Lambda Python 3.12 + API Gateway HTTP API v2 + DynamoDB + CloudFront propio`), cumpliendo la Sección 15 sin mezclar código de `tequio-dapp/`.

---

## 1. Arquitectura y solución técnica (sin bloqueo de `network_access`)

La Thank You Extension de Shopify no puede ejecutar `fetch()` externo sin aprobación previa de `network_access`. Este conector lo resuelve limpiamente así:

```text
1. Cliente elige "CoDi (Transferencia instantanea)" en Shopify Checkout
2. Shopify dispara webhook orders/create (HMAC X-Shopify-Hmac-Sha256)
   └─▶ Lambda (orders_webhook.py) crea el QR CoDi en api.pey.mx y guarda en DynamoDB
3. Thank You Extension muestra botón a /pagar/shopify/ (CloudFront propio de este stack)
4. Cliente paga en su app bancaria -> api.pey.mx dispara webhook Standard Webhooks
   └─▶ Lambda (pey_webhook.py) ejecuta GraphQL orderMarkAsPaid + nota con trackingKey
   └─▶ (Opcional) emite CloudEvent 1.0 a HUB_INGEST_URL
```

### Seguridad y cumplimiento obligatorio de Shopify
- **HMAC estricto (`401 Unauthorized`):** validado con `hmac.compare_digest` en OAuth (`oauth.py`), `orders/create` y los 3 webhooks de privacidad (`customers/data_request`, `customers/redact`, `shop/redact`).
- **Purga real en `shop/redact`:** elimina la configuración en DynamoDB y los parámetros SSM de la tienda.
- **Session Tokens JWT (`HS256`):** validados en `charges.py` para la Embedded Admin UI.
- **Doble pago sobre mismo QR:** marca `OVERPAID` en DynamoDB, agrega nota y etiqueta `codi-overpayment` vía GraphQL `orderUpdate`.

---

## 2. Pruebas en local (`pytest + moto`) y `cdk synth`

```powershell
cd c:\Proyectos\hackaton-mexico-2026\bounties\pey-shopify-app\backend
..\..\..\.venv\Scripts\pytest.exe -v

cd ..\infra
..\..\..\.venv\Scripts\python.exe app.py
```

---

## 3. Despliegue en AWS Free Tier (`$0 USD`) y Development Store

1. **Desplegar stack:**
   ```powershell
   cd c:\Proyectos\hackaton-mexico-2026\bounties\pey-shopify-app\infra
   cdk deploy -c peyMode=live
   ```
   Copia `AppUrl` (`https://dXXXX.cloudfront.net`) y `PeyWebhookUrl`.
2. **Actualizar `shopify-app/shopify.app.toml`** con tu `client_id` de Shopify Partners y el dominio CloudFront.
3. **Configurar webhook en `portal.pey.mx`** apuntando a `<AppUrl>/api/webhooks/pey/<shopDomain>`.
4. **Probar compra de `$0.01 MXN`** en tu Development Store (`MXN`) y verificar la transición automática a **Paid** en Shopify Admin.

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../../README.md)

