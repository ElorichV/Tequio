[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Por qué se eligió Tequio y qué problemáticas compila

En lugar de construir una app aislada para un solo caso de uso, **Tequio** nace de compilar **4 problemáticas reales y complementarias** del comercio mexicano en un solo ecosistema **3 en 1** (Mostrador + App Nativa Android + WordPress/WooCommerce + Shopify) con módulos 100% separables.

---

## Las 4 problemáticas compiladas

### 1. El efectivo domina y las "capturas falsas" frenan la transferencia
- **Evidencia:** De acuerdo con la **Encuesta Nacional de Inclusión Financiera (ENIF) 2024** (**INEGI / CNBV**), el **85.2%** de la población adulta utiliza el efectivo como medio de pago más frecuente en compras de **\$500 MXN o menos** (y el **63.0%** de las personas de 18 a 70 años cuenta con al menos una cuenta de ahorro formal).
- **Dolor en campo:** Cuando un cliente paga con transferencia en hora pico, el tendero o cajero recibe una captura de pantalla en el celular del cliente y **no tiene tiempo de abrir su app bancaria con fila**. El miedo a comprobantes editados hace que muchos negocios rechacen pagos digitales.
- **Cómo lo resuelve Tequio:** **La Chicharra** en el mostrador (`/desktop`) y en la **App Android** anuncia el cobro en voz alta **únicamente** cuando llega el webhook firmado (`Standard Webhooks HMAC-SHA256`) de `pey`, y emite un **PIN OTP de 6 dígitos** para validar entregas sin tocar la app del banco.

### 2. La brecha histórica de CoDi® ante la ventana del 14 de diciembre de 2026
- **Evidencia:** CoDi acumula millones de cuentas validadas pero una fracción mínima de uso activo frente al efectivo. Sin embargo, el **14 de diciembre de 2026** (mismo día de resultados del hackatón) vence el plazo de la **Circular 9/2026 de Banxico** que homologa CoDi/DiMo en todas las apps bancarias, y ya existe la **Cuenta Nivel 2 Bis** (hasta `15,000 UDIs/mes`, con `12,000 UDIs` digitales).
- **Dolor:** La infraestructura bancaria ya está lista, pero los pequeños comercios no tienen una caja registradora pensada para ellos ni un control para no rebasar su límite mensual en UDIs.
- **Cómo lo resuelve Tequio:** Integra el cálculo preventivo del límite **Nivel 2 Bis en UDIs** en tiempo real y da utilidad desde el **Día 1** con **La Libreta** (registro de efectivo en 2 toques aunque nadie pague con CoDi todavía).

### 3. Fragmentación entre mostrador físico y tienda en línea (y comisiones de ~3.5%)
- **Evidencia:** Un negocio que empieza a vender por **WooCommerce/WordPress** o **Shopify** termina con dos mundos desconectados: tarjetas que le cobran ~3.5% + IVA de comisión por venta, y un corte de caja separado del mostrador.
- **Cómo lo resuelve Tequio:** Conecta un **plugin real de WordPress/WooCommerce** y una **app real de Shopify** (ambos desplegados como stacks independientes en AWS CDK + Python + DynamoDB para cumplir la Sección 15) que cobran con CoDi a **0% comisión**, marcan las órdenes como pagadas automáticamente y consolidan sus ventas en la misma libreta vía **CloudEvents 1.0**.

### 4. Falta de reputación verificable para crédito y proveedores (sin cripto como pago)
- **Dolor:** Al cobrar en efectivo o en libretas de papel, el microcomercio no tiene historial demostrable ante proveedores o financieras; pero tampoco quiere subir sus montos de venta ni datos personales a una blockchain pública ni lidiar con MetaMask.
- **Cómo lo resuelve Tequio:** El dinero viaja **100% en pesos por SPEI/CoDi** directo a la CLABE del comercio (cero custodia, patrón BYOK). Un relayer patrocinado ancla en **Base Sepolia** (`TequioRegistry.sol`) únicamente **huellas `keccak256` con sal** de recibos y entregas OTP: reputación portable y auditable sin exponer montos ni datos personales.

---

## Por qué esta arquitectura "3 en 1 separable" maximiza valor y protege IP
- **Para el comercio:** Una sola libreta para efectivo, mostrador Android/Desktop, WooCommerce y Shopify.
- **Para el jurado del Hackatón:** Demuestra dominio completo del API de `pey` (`/codi/qr`, `/codi/pn`, `/payment-link/create`, `/bank-account`, `/transaction/*`, `Standard Webhooks`, idempotencia y caso borde `OVERPAID`) con costos reales de **\$0.01 USD/mes** en demo y **~\$0.04 USD/comercio/mes** a escala de 1,000 comercios.
- **Para la Sección 15 (Propiedad Intelectual):** Los dos bounties (`bounties/pey-wordpress-plugin/` y `bounties/pey-shopify-app/`) son 100% autónomos y pueden entregarse por separado a `pey` sin ceder el Core de Tequio.

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

