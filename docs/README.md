[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Documentación de Tequio + Bounties (`Hackatón México 2026`)

La documentación está organizada en **3 niveles** para que, al abrir el repositorio público, cualquier juez o colaborador encuentre de inmediato los fundamentos, y al mismo tiempo esté disponible toda la investigación interna profunda.

---

## 1. `docs/` — Fundamentos, Regulación, Despliegue y Campo (Nivel Principal)
- **[POR_QUE_TEQUIO_Y_PROBLEMATICAS.md](POR_QUE_TEQUIO_Y_PROBLEMATICAS.md):** Por qué se eligió esta idea y cómo compila **4 problemáticas reales de comercios mexicanos** en un solo ecosistema 3 en 1 separable.
- **[FUNDAMENTOS_ELECCION_DEL_PROYECTO.md](FUNDAMENTOS_ELECCION_DEL_PROYECTO.md):** Sustento estratégico de por qué se escogió el tema, comparativa de descartes, Modelo Dual Tienda/Cliente y viabilidad económica.
- **[FUNDAMENTACION_LEGAL_Y_API.md](FUNDAMENTACION_LEGAL_Y_API.md):** Marco regulatorio mexicano (Banxico Circular 14/2017 y 9/2026, Cuenta Nivel 2 Bis, Ley Fintech LRITF, LFPDPPP, Código de Comercio, SAT/CFDI), reglas del hackatón, especificación `OpenAPI 2026-10-20` de `pey` y matriz de evaluabilidad.
- **[MODELO_BASE_DE_DATOS_DYNAMODB.md](MODELO_BASE_DE_DATOS_DYNAMODB.md):** Arquitectura Single-Table en DynamoDB para **Modo Negocio (`MERCHANT`) vs. Modo Cliente (`CUSTOMER`)**, guardado seguro de CLABEs (`clabeLast4` + SSM `SecureString`) y derechos ARCO.
- **[PROTOCOLO_PRUEBAS_DE_CAMPO.md](PROTOCOLO_PRUEBAS_DE_CAMPO.md):** Guion de 90 s, reglas de privacidad (`mock`), 8 preguntas y bitácora Ronda 1 → Cambios → Ronda 2 en comercios reales.
- **[GUIA_DESPLIEGUE_AWS_FREE_TIER.md](GUIA_DESPLIEGUE_AWS_FREE_TIER.md):** Cómo montar la cuenta fija de AWS en `$0 USD` (Free Tier), conectar dominio propio en Namecheap (`axellinares.dev` o GitHub Student Pack), VPS/EC2 y App Nativa Android.
- **[PENDIENTES_CONFIGURACION.md](PENDIENTES_CONFIGURACION.md):** Checklist de API keys, SSM, Base Sepolia y fechas límite.
- **[pey-api-reference.md](pey-api-reference.md)** y **[premios-y-reglas.md](premios-y-reglas.md):** Referencias verificadas del API de `pey` y de la convocatoria oficial.

---

## 2. `docs/presentacion/` — Material Visual e Interactivo
- **[presentacion-tequio.html](presentacion/presentacion-tequio.html):** Presentación automática de 12 láminas con subtítulos sincronizados, voz opcional y flujo completo (incluyendo Android).
- **[guia-interactiva-aws-presentacion.html](presentacion/guia-interactiva-aws-presentacion.html):** Simulador visual del flujo AWS local (`API Gateway -> Lambda -> DynamoDB -> WebSocket -> Base Sepolia`) y Q&A del jurado.
- **[GUIA_PALITOS_Y_BOLITAS.md](presentacion/GUIA_PALITOS_Y_BOLITAS.md):** Explicación sencilla sin tecnicismos.

---

## 3. `docs/interno/` — Investigación Profunda y Prompts de Trabajo
- **[interno/research/](interno/research/README.md):** Los **10 documentos** de investigación exhaustiva elaborados con Devin y auditados por Antigravity (`01` OpenAPI `pey`, `02` Plan Tequio, `03` WordPress Bounty, `04` Shopify Bounty, `05` Contratos congelados, `06` Simulación costos AWS, `07` Propuesta 3 en 1, `08` Copy sitio `/`, `09` Machote 12 láminas, `10` Resumen ejecutivo).
- **[interno/PROMPT_PARA_DEVIN.md](interno/PROMPT_PARA_DEVIN.md):** Prompt de coordinación inicial.
- **[interno/PROMPT_GEMINI_DEEP_RESEARCH_Y_NOTEBOOKLM.md](interno/PROMPT_GEMINI_DEEP_RESEARCH_Y_NOTEBOOKLM.md):** Prompt maestro para auditoría externa profunda con Gemini Web y NotebookLM.

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

