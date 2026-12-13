[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Modelo de Base de Datos DynamoDB: Modo Negocio vs. Modo Cliente y CLABEs

Este documento explica cómo **Tequio** (`TequioTable` en **Amazon DynamoDB**) separa los dos modos de operación (**Negocio** y **Cliente**) y cómo guarda **claves CLABE y datos para transferencias** cumpliendo la **LFPDPPP** y sin concentrar fondos.

---

## 1. Las 2 Opciones de Cuenta (`accountMode`: `MERCHANT` vs `CUSTOMER`)

| Opción | Para quién es | Qué guarda en DynamoDB | Qué puede hacer |
|---|---|---|---|
| **`MERCHANT` (Negocio)** | Puesto de tianguis, papelería, pyme o tienda en línea | `ACC#<accountId>` (`PROFILE`), `BANK#<id>` (cuentas CLABE receptoras), `SALE#<id>`, `CASH#<id>`, `DAY#<fecha>`, `MONTH#<YYYY-MM>`, `CHANNEL#<id>` | Cobrar con CoDi QR/Push, usar *La Chicharra*, registrar efectivo en *La Libreta*, validar PIN OTP, monitorear límite **Nivel 2 Bis en UDIs** y conectar WordPress/Shopify. |
| **`CUSTOMER` (Cliente)** | Comprador final que paga o recibe reembolsos/transferencias | `USER#<userId>` con `TPROFILE#<profileId>` (perfiles de transferencia propios del cliente) + acceso de lectura a recibos `SALEID#<saleId>` | Guardar sus **claves CLABE** y datos bancarios de forma segura (para devoluciones/reembolsos o transferencias frecuentes), consultar sus recibos verificables y borrar sus datos (Derecho ARCO). |

> **Nota:** Una misma persona puede crear su cuenta en modo `CUSTOMER` o `MERCHANT` (`POST /api/accounts` con `"accountMode": "CUSTOMER"` o `"MERCHANT"`).

---

## 2. Cómo se guardan las claves CLABE y datos para transferencias (Seguridad por Diseño)

Para evitar que una filtración o lectura de la base de datos exponga CLABEs completas:
1. **Validación estricta Banxico (`3-7-1`):** Antes de aceptar cualquier CLABE (`tequio-dapp/backend/tequio/bank.py`), se valida longitud de 18 dígitos y el dígito verificador oficial.
2. **Detección automática de banco:** A partir de los primeros 3 dígitos (`BANKS_BY_PREFIX`), el sistema identifica el banco (`002` Banamex, `012` BBVA, `014` Santander, `072` Banorte, `127` Banco Azteca, `638` Nu México, `646` STP, `722` Mercado Pago, etc.).
3. **Separación DynamoDB vs. SSM `SecureString`:**
   - En **DynamoDB (`TequioTable`)** **NUNCA** se guarda la CLABE completa en texto plano: solo se guarda `clabeLast4` (últimos 4 dígitos), `bankCode`, `bankName`, `beneficiaryName`, `alias` y `purpose` (`REFUND` | `FAVORITE_MERCHANT` | `PERSONAL`).
   - La **CLABE completa** (cuando se requiere para transferencia o devolución) se cifra con KMS en **AWS SSM Parameter Store (`SecureString` Standard, `$0/mes`)** bajo `/tequio/users/<userId>/tprofiles/<profileId>/clabe` (para clientes) o `/tequio/accounts/<accountId>/bank/<id>/clabe` (para negocios).
4. **Derecho de Cancelación (ARCO):** Al llamar `DELETE /api/customer/transfer-profiles/{profileId}`, se elimina tanto el registro en DynamoDB como el parámetro cifrado en SSM.

---

## 3. Esquema Single-Table (`TequioTable`)

```mermaid
erDiagram
  ACCOUNT ||--o{ BANK_ACCOUNT : "tiene cuentas receptoras"
  ACCOUNT ||--o{ SALE : "cobra ventas CoDi"
  ACCOUNT ||--o{ CASH_ENTRY : "registra efectivo"
  ACCOUNT ||--o{ CHANNEL : "conecta WP/Shopify"
  USER ||--o{ TRANSFER_PROFILE : "guarda CLABEs modo Cliente"
  SALE ||--o| ONCHAIN_OUTBOX : "ancla hash en Base Sepolia"
```

| Entidad | `PK` | `SK` | Datos principales |
|---|---|---|---|
| **Perfil Negocio / Cliente** | `ACC#<accountId>` | `PROFILE` | `displayName`, `accountMode` (`MERCHANT` \| `CUSTOMER`), `entityType`, `merchantIdHash` |
| **Usuario / Login** | `LOGIN#<handle>` | `USER` | `userId` (y `USER#<userId>` / `PROFILE` guarda `pinHash` con `scrypt`) |
| **CLABE del Negocio** | `ACC#<accountId>` | `BANK#<bankAccountId>` | `alias`, `beneficiaryName`, `bankCode`, `bankName`, `clabeLast4`, `codiStatus` |
| **CLABE / Perfil del Cliente** | `USER#<userId>` | `TPROFILE#<profileId>` | `alias`, `beneficiaryName`, `bankCode`, `bankName`, `clabeLast4`, `purpose` *(CLABE completa cifrada en SSM)* |
| **Venta CoDi** | `ACC#<accountId>` | `SALE#<saleId>` | `amountCents`, `numRef`, `codiQrId`, `status`, `otpHash`, `onchain` |
| **Idempotencia Webhook** | `WH#<accountId>#<whId>` | `WH` | `type`, `ttl` (7 días) — escritura condicional `attribute_not_exists(PK)` |
| **Corte Diario / Mensual** | `ACC#<accountId>` | `DAY#<YYYY-MM-DD>` / `MONTH#<YYYY-MM>` | `codiCents`, `cashInCents`, `cashOutCents`, `digitalCents` (para tope **Nivel 2 Bis**) |

---

## 4. Endpoints del Modo Cliente (`handlers/customer.py`)

- `POST /api/customer/transfer-profiles` — Registra una CLABE validada (`3-7-1`), detecta banco y la cifra en SSM.
- `GET /api/customer/transfer-profiles` — Lista las cuentas de transferencia del cliente (solo `clabeLast4`, banco y beneficiario).
- `DELETE /api/customer/transfer-profiles/{profileId}` — Elimina el perfil en DynamoDB y el secreto en SSM.
- `GET /api/customer/receipts/{saleId}` — Verifica un recibo sin exponer CLABEs ni PII del comercio.

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

