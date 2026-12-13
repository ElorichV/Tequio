# Roadmap de migración a Offsite Payments App API (Shopify Payments Partner)

Actualmente este entregable implementa la **Opción A** (método manual `CoDi` + webhook `orders/create` + Thank You Extension sin `network_access` + mutación GraphQL `orderMarkAsPaid`), la cual funciona hoy al 100% en cualquier Shopify Development Store sin esperar aprobación de Partner.

Cuando `pey` obtenga estatus aprobado de **Shopify Payments Partner**, la migración a **Offsite Payments App API** reutiliza las mismas Lambdas Python y tabla DynamoDB:

1. **Start Payment Session (`payment_session_url`):** reemplaza `orders/create` creando el QR CoDi y devolviendo `redirect_url` a `/pagar/shopify/`.
2. **Resolve (`paymentSessionResolve`):** reemplaza `orderMarkAsPaid` al llegar el webhook `Standard Webhooks` de `pey`.
3. **Reject (`paymentSessionReject`):** se invoca cuando expira el QR o `GET /transaction/codi/qr/{id}` reporta rechazo.
