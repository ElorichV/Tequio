[⬅️ Volver al README principal](../README.md)

# Documentación de Tequio + Bounties (`Hackatón México 2026`)

La documentación pública está organizada en **3 secciones** para que cualquier juez o colaborador encuentre de inmediato los fundamentos, la validación técnica/fiscal, las presentaciones interactivas y los reportes de respaldo.

---

## 1. `docs/` — Fundamentos, Regulación, Despliegue y Validación
- **[VALIDACION_Y_CUMPLIMIENTO_ENTREGA.md](VALIDACION_Y_CUMPLIMIENTO_ENTREGA.md):** Checklist de cumplimiento técnico (`api.pey.mx`, AWS CDK, Ticket Digital, CFDI 4.0, Factura Global `XAXX010101000`, `53/53 pytest`).
- **[POR_QUE_TEQUIO_Y_PROBLEMATICAS.md](POR_QUE_TEQUIO_Y_PROBLEMATICAS.md):** Por qué se eligió esta idea y cómo compila **4 problemáticas reales de comercios mexicanos** en un solo ecosistema 3 en 1 separable.
- **[FUNDAMENTOS_ELECCION_DEL_PROYECTO.md](FUNDAMENTOS_ELECCION_DEL_PROYECTO.md):** Sustento estratégico, comparativa de descartes, Modelo Dual Tienda/Cliente y viabilidad económica.
- **[FUNDAMENTACION_LEGAL_Y_API.md](FUNDAMENTACION_LEGAL_Y_API.md):** Marco regulatorio mexicano (Banxico Circular 14/2017 y 9/2026, Cuenta Nivel 2 Bis, LRITF, LFPDPPP, Código de Comercio, SAT/CFDI), reglas del hackatón y especificación `OpenAPI 2026-10-20` de `pey`.
- **[MODELO_BASE_DE_DATOS_DYNAMODB.md](MODELO_BASE_DE_DATOS_DYNAMODB.md):** Arquitectura Single-Table en DynamoDB para **Modo Negocio (`MERCHANT`) vs. Modo Cliente (`CUSTOMER`)**, guardado seguro de CLABEs (`clabeLast4` + SSM `SecureString`) y derechos ARCO.
- **[PROTOCOLO_PRUEBAS_DE_CAMPO.md](PROTOCOLO_PRUEBAS_DE_CAMPO.md):** Guion de 90 s, reglas de privacidad, 8 preguntas y bitácora de validación en comercios reales.
- **[GUIA_DESPLIEGUE_AWS_FREE_TIER.md](GUIA_DESPLIEGUE_AWS_FREE_TIER.md):** Cómo desplegar los 3 stacks AWS CDK en Free Tier (`$0 USD`), dominio propio y App Nativa Android.
- **[pey-api-reference.md](pey-api-reference.md)** y **[premios-y-reglas.md](premios-y-reglas.md):** Referencias verificadas del API de `pey` y de la convocatoria oficial.

---

## 2. `docs/presentacion/` — Material Visual e Interactivo
- **[presentacion-tequio.html](presentacion/presentacion-tequio.html):** Presentación automática de 12 láminas con subtítulos sincronizados y flujo completo.
- **[guia-interactiva-aws-presentacion.html](presentacion/guia-interactiva-aws-presentacion.html):** Simulador visual del flujo AWS (`API Gateway -> Lambda -> DynamoDB -> WebSocket -> Base Sepolia`) y Q&A del jurado.
- **[expediente-interactivo-jurado.html](presentacion/expediente-interactivo-jurado.html):** Expediente interactivo para evaluación del jurado.
- **[presentacion-entrevista-comercios.html](presentacion/presentacion-entrevista-comercios.html):** Deck visual para entrevistas y pruebas de campo en comercios.

---

## 3. `docs/reportes/` — Reportes Técnicos, Normativos y de Producto
- **[01-fuentes-primarias-verificadas.md](reportes/01-fuentes-primarias-verificadas.md):** Fuentes primarias oficiales consultadas (`hackatonmexico.com`, `docs.pey.mx`, ENIF 2024, Banxico, DOF, CFF).
- **[02-auditoria-tecnica-api-pey-aws.md](reportes/02-auditoria-tecnica-api-pey-aws.md):** Auditoría de endpoints `api.pey.mx`, Standard Webhooks e idempotencia en DynamoDB.
- **[03-marco-normativo-ticket-cfdi.md](reportes/03-marco-normativo-ticket-cfdi.md):** Regulación financiera, Ticket Digital, autofacturación CFDI 4.0 y corte para Factura Global (`XAXX010101000`).
- **[04-decisiones-de-producto-y-arquitectura.md](reportes/04-decisiones-de-producto-y-arquitectura.md):** Decisiones de Multi-CLABE, switch Cliente ↔ Negocio y flujo QR/Push en Android.
