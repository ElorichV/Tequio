[⬅️ Volver al README principal](../../README.md)

# Reporte 04 — Decisiones de Producto y Arquitectura (Multi-CLABE, Roles y QR)

---

## 1. Posicionamiento Omnicanal de Tequio

Tequio unifica en un mismo ecosistema modular:
- **Mostrador físico y App Nativa Android** (Kotlin + Jetpack Compose + La Chicharra con voz `es-MX` + PIN OTP de 6 dígitos + La Libreta con cálculo UDI Nivel 2 Bis).
- **Bounty 1 — Plugin WordPress / WooCommerce** (`bounties/pey-wordpress-plugin/`, stack independiente AWS CDK + Lambda Python + DynamoDB).
- **Bounty 2 — App Shopify** (`bounties/pey-shopify-app/`, stack independiente AWS CDK + Lambda Python + DynamoDB).
- **Capa transversal de Ticket Digital + Autofacturación CFDI 4.0 + Corte de Factura Global (`XAXX010101000`)** sin almacenar llaves CSD `.key` del SAT.

---

## 2. Decisiones de Producto para Android y Multi-CLABE

- **Multi-CLABE:** Registrar cuentas vía portal o `POST /bank-account`, consultar estado con `GET /bank-account/:id` (`PENDING -> PROCESSING -> ACTIVE`, hasta 5 días hábiles ante Banxico) y enrutar cobros mediante `bankAccountId` en `ACTIVE`. Permitir pruebas con \$0.01 MXN durante la activación y mostrar solo los **últimos 4 dígitos** de CLABE en la UI.
- **Roles:** Pedir rol inicial rápido al entrar, pero mantener un **switch Cliente ↔ Negocio** accesible en el perfil para quienes compran, cobran y usan múltiples cuentas.
- **Escáner QR en Android:** Usarlo como apoyo/lectura secundaria; la autorización del pago ocurre en la app bancaria del pagador y en México no existe un Intent/deep link universal único como `upi://pay` en India. Combinar `POST /codi/qr` (renderizando QR desde `qrString` en cliente) y `POST /codi/pn` (notificación push CoDi).

---

[⬅️ Volver al README principal](../../README.md)
