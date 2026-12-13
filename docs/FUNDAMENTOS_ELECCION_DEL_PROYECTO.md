[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Fundamentos de Elección del Proyecto: Por qué Tequio + Bounties

Documento de sustento estratégico que explica **por qué elegimos este tema**, cómo compilamos las problemáticas del concurso y por qué nuestra arquitectura **Dual (Tienda + Cliente) y 3 en 1 separable** supera a las alternativas simples.

---

## 1. Por qué elegimos este tema (y no un bot o wallet genérica)

Al revisar las ideas propuestas para el **Hackatón México 2026** (`hackatonmexico.com/ideas`), notamos que la mayoría de los equipos se concentraban en un solo canal (un chatbot de WhatsApp o una pantalla estática de QR). Elegimos **Tequio** porque ataca la raíz completa del problema en México en el momento regulatorio exacto:

1. **Sustento estadístico verificable (ENIF 2024 — INEGI / CNBV):**
   - En población de **18 a 70 años**, el **85.2%** utiliza el efectivo como medio más frecuente en compras de **\$500 MXN o menos** (y el **63.0%** cuenta con al menos una cuenta de ahorro formal).
   - El problema no es falta de cuentas bancarias; es **desconfianza en el mostrador** (miedo a capturas de pantalla falsas cuando hay fila) y **falta de herramientas para el comercio**.
2. **Ventana regulatoria de Banxico (diciembre de 2026):**
   - El **14 de diciembre de 2026** vence el plazo de la **Circular 9/2026 de Banxico** (reforma a la Circular 14/2017) para homologar CoDi® y DiMo® en las apps bancarias; además, la **Circular 11/2026** (reforma a la Circular 3/2012) creó la **Cuenta Nivel 2 Bis** (hasta `15,000` UDIs mensuales, de las cuales **al menos `12,000` UDIs** deben provenir de medios de pago digitales, calculadas con la UDI oficial Banxico/DOF). *(Nota: en `pey.build/prizes` el cierre oficial de entregas del hackatón es el 15 de diciembre y el anuncio de ganadores el 19 de diciembre de 2026).*
3. **Modelo Dual Real: Tienda (`MERCHANT`) + Cliente (`CUSTOMER`) en la misma Base de Datos:**
   - Un **Negocio** (ej. un centro de copias desde su PC o un puesto con su App Android) necesita cobrar rápido, escuchar confirmación auditiva (*La Chicharra*), validar entregas con **PIN OTP** y llevar su corte (*La Libreta*).
   - Un **Cliente** necesita poder guardar sus **CLABEs** de forma segura (para devoluciones o transferencias sin exponer la CLABE en texto plano) y verificar sus recibos sin depender de la palabra del vendedor.

---

## 2. Por qué "3 en 1 Separable" (La Base + WordPress + Shopify)

| Decisión de diseño | Qué descartamos | Por qué elegimos nuestro enfoque |
|---|---|---|
| **Cero cripto como medio de pago** | Cobrar en stablecoins o pedir MetaMask al tendero | Violaría el espíritu regulatorio de CoDi/pey y expulsaría al 99% de los comercios reales. En Tequio el dinero viaja **100% en pesos (MXN) vía SPEI/CoDi**; Base Sepolia solo ancla huellas `keccak256` sin PII ni montos. |
| **Cero concentración de fondos (BYOK)** | Recibir todo en una cuenta maestra y dispersar | Evita operar como IFPE sin licencia (LRITF). Cada comercio trae su propia API Key (`pey`) y su propia CLABE `ACTIVE` cifradas en **AWS SSM `SecureString` (`$0/mes`)**. |
| **3 stacks AWS CDK independientes** | Un solo monolito mezclando Tequio + WP + Shopify | Cumple al 100% la **Sección 15** del reglamento (cesión de IP de Bounties sin ceder el Core de Tequio) y los requisitos obligatorios de `pey.build/prizes` (**AWS CDK + Lambda Python + API Gateway + DynamoDB**). |
| **Web Escritorio + App Nativa Android** | Solo página móvil PWA | La App Nativa Android (`Kotlin + Jetpack Compose`) funciona mucho más rápido en celulares de gama baja y 3G/4G con `EncryptedSharedPreferences`, cámara QR nativa y voz `es-MX`. |

---

## 3. Evidencia de mercado e impacto económico real (verificado 10 dic 2026)

Con base en investigación de campo digital y fuentes oficiales (`docs/interno/research/14-investigacion-campo-y-mercado-muse.md`):

1. **Mercado enorme y listo en hardware, pero bloqueado en pagos:**
   - México tiene **~5.47 millones de unidades económicas** (**95.4%** microempresas, Censos Económicos 2024).
   - Solo el **13.5%** de las microempresas acepta tarjeta, y el **29%** de los comercios ya perdió al menos una venta por no tener el método de pago solicitado; sin embargo, el **94%** tiene smartphone y el **87.9%** tiene internet en el negocio (estudio FINABIEN + CONCANACO SERVYTUR, sep 2026, 894 comercios en 31 estados).
2. **El fraude de capturas falsas es real y creciente:**
   - CONDUSEF registró **34,325 reclamaciones** por posible fraude en banca múltiple entre enero y mayo de 2026 (**+18%** frente a 2025), sumado a alertas oficiales de Fiscalías y Policía Cibernética por "depósitos fantasma". *La Chicharra* elimina la decisión bajo presión en la fila: solo suena cuando el webhook firmado de `pey` confirma el abono real.
3. **Oportunidad CoDi® y UDI oficial (10 dic 2026):**
   - Hay **23.2 millones** de cuentas CoDi validadas (jul 2026), pero apenas **4.4 millones** de pagos CoDi en 2025 (6 de cada 10,000 SPEI). Con la **Circular 9/2026** (14 dic 2026) homologando el flujo en todos los bancos y la **Cuenta Nivel 2 Bis** (Circular 11/2026, UDI `\$8.980803` al 10 dic 2026 = **~\$134,712 MXN** mensuales, mínimo **~\$107,770 MXN** digitales, sin RFC), Tequio entrega la caja registradora que faltaba.
4. **Ahorro real por perfil de negocio (tarifas oficiales dic 2026 con IVA vs. Tequio CoDi 0%):**
   - **Papelería / Centro de copias** (ticket `\$45`, Clip `2.99% + \$1 + IVA` → **6.05%** efectivo): ahorra **\$19,590 MXN/año** (+15.1% utilidad neta).
   - **Cafetería / Taquería** (ticket `\$85`, Mercado Pago Point `3.5% + IVA` → **4.06%**): ahorra **\$24,847 MXN/año** (+10.8% utilidad neta).
   - **Tienda de abarrotes** (ticket `\$120`, Clip regular → **4.44%**): ahorra **\$31,932 MXN/año** (+22.2% utilidad neta).
   - **E-commerce PyME WooCommerce / Shopify** (ticket `\$650`, Stripe `3.6% + \$3` → **4.71%**; en México **84 de cada 100** carritos se abandonan y el **28%** por no hallar método de pago, AMVO 2026): ahorra **\$44,099 MXN/año** (+23.6% utilidad neta) + recuperación de carritos sin tarjeta.

---

## 4. Viabilidad económica demostrada

Usando servicios *Always Free* de AWS (HTTP API v2, Lambda Python ARM64, DynamoDB On-Demand, SSM Standard y CloudFront, **sin NAT Gateway ni RDS**), la plataforma cuesta **\$0.05 USD/mes** en demo y **~\$0.06 USD por comercio al mes** a escala de 1,000 negocios, lo que permite operar con **0% de comisión por transacción** para el comerciante.

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

