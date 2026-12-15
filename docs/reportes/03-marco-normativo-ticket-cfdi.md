[⬅️ Volver al README principal](../../README.md)

# Reporte 03 — Marco Normativo Mexicano, Ticket Digital y Flujo SAT (CFDI 4.0 + Factura Global)

> **Nota normativa (sin asesoría legal, fiscal ni contable vinculante):** Este reporte resume los puntos normativos verificados para **Tequio** y sus integraciones en WordPress y Shopify.

---

## 1. Estadística y Regulación Financiera / SPEI / CoDi®

- **ENIF 2024 (INEGI / CNBV):** Refiere el alto uso del efectivo en compras cotidianas de monto bajo (≤ \$500 MXN) y la tenencia de cuentas de ahorro; cualquier cifra citada en el repositorio debe atribuirse explícitamente a INEGI / ENIF 2024 distinguiendo hogares vs. comercios.
- **Banxico — Circular 14/2017 y Circular 9/2026:** La Circular 14/2017 regula el SPEI; la convocatoria de Hackatón México referencia la Circular 9/2026 y el 14 de diciembre de 2026 como fecha nacional de entrada en vigor de nuevas reglas de pagos digitales. CoDi® es esquema/marca de Banco de México sobre SPEI; `pey` (Koshi SA de CV) es integrador/API pública, no banco central ni institución de crédito.
- **Cuenta Nivel 2 Bis y UDI:** Los topes de cuentas simplificadas se expresan en UDIs (`15,000` UDIs total y `12,000` UDIs digitales); su equivalencia en MXN depende del valor oficial de la UDI publicado por Banxico/DOF en la fecha de consulta.
- **LRITF, LFPDPPP y Código de Comercio:** Al liquidar en MXN vía CoDi®/SPEI sin custodiar saldos de terceros en billetera propia, no se opera como IFPE ni con activos virtuales (LRITF Art. 30 / Circular 4/2019). Se aplican principios de minimización de datos personales y derechos ARCO (LFPDPPP) y reglas de mensajes de datos y registros electrónicos (Código de Comercio, Arts. 89–97).

---

## 2. Ticket Digital de Compra, Autofacturación CFDI 4.0 y Factura Global (SAT)

- **Distinción clave:** Un comprobante de cobro/ticket de Tequio acredita la operación y el pago verificado en servidor (vinculado a `transactionId`, `trackingKey` y [CEP de Banxico](https://www.banxico.org.mx/cep/)), pero **no sustituye un CFDI timbrado** ni convierte a Tequio en PAC.
- **Flujo implementado (sin almacenar certificados `.key` del SAT):**
  1. **Ticket Digital Verificado (`PUBLICO_EN_GENERAL` por defecto):** Se genera al confirmar el pago e incluye folio (`ticket_folio`), enlace seguro (`ticket_token`), datos de rastreo CoDi/CEP y aviso explícito de que no sustituye un CFDI.
  2. **Solicitud de Factura CFDI 4.0:** Desde el ticket (QR o botón en Android/WP/Shopify), el comprador o el comercio puede capturar los datos fiscales requeridos para CFDI 4.0 (`RFC`, Nombre/Razón Social en mayúsculas, CP fiscal de 5 dígitos, Régimen Fiscal, Uso de CFDI; `FormaPago: "03"` Transferencia, `MetodoPago: "PUE"`).
  3. **Corte para Factura Global (`XAXX010101000`):** Agrupa los tickets no facturados individualmente del periodo para facilitar la emisión de la Factura Global con receptor genérico `XAXX010101000`, `PUBLICO EN GENERAL`, Régimen `616`, Uso `S01` y desglose por ticket (`NoIdentificacion`).

---

[⬅️ Volver al README principal](../../README.md)
