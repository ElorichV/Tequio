[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Premios, Bounties y Reglas Críticas — Hackatón México 2026

Fuentes verificadas el 2–3 de diciembre de 2026:
- `https://pey.build/prizes`
- `https://hackatonmexico.com/reglas`

---

## 1. Premios Generales (Top 100 — cualquier stack permitido)

| Posición | Recompensa |
|---|---|
| **1er lugar** | **\$60,000 MXN** en efectivo + 12 meses gratis Plan MAX + Visita a Google CDMX (*Google Day*) + Publicación y promoción |
| **2do lugar** | **\$30,000 MXN** en efectivo + 12 meses gratis Plan MAX + Visita a Google CDMX (*Google Day*) + Publicación y promoción |
| **3er lugar** | **\$15,000 MXN** en efectivo + 12 meses gratis Plan MAX + Visita a Google CDMX (*Google Day*) + Publicación y promoción |
| **Lugares 4 al 10** | 12 meses gratis Plan MAX + Publicación y promoción |
| **Lugares 11 al 50** | 12 meses gratis Plan PRO |
| **Lugares 51 al 100** | 6 meses gratis Plan PRO |

---

## 2. Bounties de `pey` (recompensa adicional e independiente)

| Bounty | Premio | Condición |
|---|---|---|
| **Shopify Bounty** (patrocina `pey`) | **\$60,000 MXN** + 12 meses gratis Plan MAX | 1 solo ganador; puede quedar desierto si no cumple estándares. Obligatorio construir una **app real para Shopify**. |
| **WordPress Bounty** (patrocina `pey`) | **\$60,000 MXN** + 12 meses gratis Plan MAX | 1 solo ganador; puede quedar desierto si no cumple estándares. Obligatorio construir una **app/plugin real para WordPress**. |

### Requisitos técnicos OBLIGATORIOS para elegibilidad a los Bounties (`pey.build/prizes`)
- **Infraestructura:** **AWS CDK** — *Todo el proyecto se despliega con CDK.*
- **APIs:** **AWS Lambda + API Gateway** — *Con las funciones escritas en **Python**.*
- **Base de datos:** **DynamoDB** — *Solo si tu proyecto guarda datos.*

*(No hay otras especificaciones técnicas cerradas publicadas para Shopify ni WordPress; la calidad de integración real, instalación sencilla para comercios, seguridad y cumplimiento estricto de AWS CDK + Python Lambda + API Gateway + DynamoDB definen al ganador).*

---

## 3. Reglas clave que condicionan nuestra arquitectura

1. **Múltiples proyectos por equipo (Sección 4):** Un equipo (1 a 5 personas) puede postular y entregar **múltiples proyectos** distintos en el Portal (`pey.build`). Un mismo proyecto no puede entregarse en dos equipos.
2. **Trabajo previo permitido si se declara (Sección 9):** Cualquier lógica o módulo inspirado o tomado de `hackaton_grok_pey` debe declararse explícitamente en la Entrega.
3. **Entregables obligatorios al 12 de diciembre 23:59 CDMX (Sección 10):**
   - Nombre y descripción (`<=500 palabras`) explicando cómo usa el API de `pey`.
   - **Demo Pública** sin invitación (o credenciales de prueba explícitas).
   - **Video de demostración `<=3 minutos`** mostrando el flujo completo de un cobro CoDi real (`$0.01 MXN`) desde la generación hasta la reacción del proyecto.
   - Declaración de componentes previos y de terceros.
   - Instrucciones de prueba (`<=1000 palabras`).
4. **Propiedad Intelectual en Bounties (Sección 15):**
   - Inscribirse en un bounty **NO excluye** de los premios generales.
   - Ganar un bounty implica **cesión de derechos patrimoniales** del *Entregable del Bounty* al patrocinador (`pey`).
   - **Regla de oro:** Construir cada Entregable de Bounty (**WordPress** y **Shopify**) como un **componente 100% separable** del resto del proyecto (o como proyectos independientes), así conservamos íntegra la propiedad intelectual de **Tequio** y no contaminamos los bounties con código previo.
5. **Restricciones de los Términos del API de `pey`:**
   - Prohibidos giros de **cripto** como medio de pago y **concentración de pagos**.
   - El dinero fluye 100% en MXN por CoDi/SPEI hacia la cuenta bancaria del titular; cualquier capa on-chain de Tequio se limita a anclaje de hashes de recibos, pruebas de entrega OTP y reputación sin PII ni montos públicos.

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

