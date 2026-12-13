[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../../README.md)

# Tequio explicado con palitos y bolitas

> Si alguna vez te pierdes entre palabras como *API*, *Webhook*, *DynamoDB*, *AWS CDK*, *Base Sepolia* o *Bounty*, abre este archivo. Aquí está explicado **todo el proyecto desde cero**, sin enredos.

---

## 1. ¿Qué problema estamos resolviendo? (La historia de Doña Rosa)

Imagina a **Doña Rosa**, que tiene una papelería:
- En la mañana vende copias en su **mostrador**.
- En la tarde le piden listas escolares por su **tienda en internet** (en WordPress/WooCommerce o Shopify).
- Los domingos pone un puesto en el **tianguis**.

Hoy tiene **3 problemas gigantes**:
1. **Capturas falsas:** Un cliente dice *"ya te transferí"* y le enseña una foto en su celular. Con fila de gente, Doña Rosa no puede abrir su banco para revisar si sí cayó el dinero. Hay gente que hace trampa con capturas falsas.
2. **Desorden total:** El efectivo lo anota en una libreta de papel, las transferencias quedan en el banco y lo de internet queda en otro lado. Al final del día no sabe cuánto vendió en total.
3. **Comisiones altas:** Si pone terminal de tarjeta o pasarela online, le cobran entre 3% y 4% por cada venta.

---

## 2. ¿Qué es Tequio en una sola frase?

**Tequio es una libreta inteligente con 3 puertas de entrada (mostrador, WordPress y Shopify) que cobra con CoDi sin comisiones y solo marca una venta como "Pagada" cuando el banco confirma de verdad.**

Regla de oro de Tequio:
> **Si el banco no avisa con sello oficial, nadie grita "¡Pagado!". Cero capturas falsas.**

---

## 3. Las palabras raras explicadas como para niño pequeño

| Palabra técnica | Qué es con palitos y bolitas |
|---|---|
| **CoDi** | Un sistema del Banco de México (Banxico) para pagar con código QR desde cualquier app de banco en México. **Cobra \$0 de comisión** y el dinero llega en segundos de banco a banco. |
| **pey (`api.pey.mx`)** | Es el **"puente" o enchufe** que nos deja crear códigos QR de CoDi desde nuestro código sin tardarnos 12 meses en trámites directos con Banxico. |
| **API Key** | Es la **llave de tu casa** en `pey`. Cada comercio tiene su propia llave para que el dinero caiga a **su** cuenta bancaria (nunca a la nuestra). |
| **CLABE / `bankAccountId`** | Es el número de cuenta bancaria de 18 dígitos donde llega el dinero. En `pey`, cuando registras una CLABE, te dan un apodo interno (`bankAccountId`) y Banxico la aprueba en ~5 días. |
| **Webhook (Standard Webhooks)** | Es un **timbre automático con firma secreta**. Cuando el cliente paga en su banco, `pey` toca nuestro timbre y nos manda un sobre sellado con firma matemática (`HMAC-SHA256`). Así sabemos al 100% que el aviso es real y no un truco. |
| **WebSocket** | Es como un **walkie-talkie abierto todo el tiempo** entre el teléfono del cajero y la computadora del mostrador. En cuanto el teléfono pide cobrar \$0.01, el QR aparece en la computadora en menos de 1 segundo sin refrescar la página. |
| **PIN OTP (6 dígitos)** | Es un **boleto secreto de un solo uso** para entregar lo comprado. Primero se confirma el pago; luego el cliente da ese PIN de 6 números y el cajero lo teclea para probar que sí entregó el producto. |
| **AWS Lambda (Python)** | Son **pequeños trabajadores robots** en la nube de Amazon (escritos en Python) que solo despiertan cuando alguien hace clic o llega un pago, hacen su trabajo en medio segundo y se vuelven a dormir. Por eso cuesta casi \$0. |
| **API Gateway** | Es la **recepcionista** en la puerta de Amazon que recibe cada petición (de la computadora, del celular o de `pey`) y se la pasa al robot Lambda correcto. |
| **DynamoDB** | Es el **archivero ultrarrápido** donde guardamos las cuentas de los comercios, sus ventas, su libreta de efectivo, las conexiones abiertas y el registro de avisos para nunca contar un pago dos veces. |
| **AWS CDK** | Es un **plano de LEGO automático**. En lugar de picar 50 botones a mano en Amazon para crear la recepcionista, los robots y el archivero, escribimos un archivo en Python (`TequioStack`) y con un solo comando (`cdk deploy`) Amazon arma todo solito. |
| **SSM Parameter Store** | Es la **caja fuerte gratis** de Amazon donde guardamos las llaves secretas (`PEY_API_KEY`) cifradas para que nadie las vea nunca en el código ni en pantalla. |
| **Base Sepolia (DApp / Blockchain)** | Es un **cuaderno público con tinta indeleble** (en modo pruebas gratis). **OJO:** aquí **NO** metemos dinero ni criptomonedas. Solo anotamos una **huella digital (hash)** que prueba *"el martes a las 3:00 pm hubo un pago confirmado y entregado"*, pero **sin escribir cuánto dinero fue ni quién pagó** (así nadie puede extorsionar al puesto). |
| **Idempotencia** | Es la regla de **"no contar dos veces el mismo billete"**. Si `pey` nos manda el mismo aviso dos veces por error de internet, revisamos el número de aviso (`webhook-id`) en el archivero y lo ignoramos la segunda vez. |
| **Pago múltiple en un QR (`Overpayment`)** | En CoDi, si alguien escanea el mismo QR dos veces antes de que venza, el banco sí deja pasar los dos pagos. Tequio detecta ese segundo pago, **no descuenta inventario dos veces** y prende una alerta: *"Ojo, pagaron doble, revisa para devolver"*. |
| **Bounty** | Es un **premio extra de \$60,000 MXN** que patrocina `pey` aparte del premio general: uno para una app real de **WordPress/WooCommerce** y otro para una app real de **Shopify**. Si ganas un bounty, le cedes a `pey` solo el código de esa app (no el resto de Tequio). |

---

## 4. ¿Cómo funciona todo junto? (Las 3 apps en 1)

```text
                       ┌──────────────────────────────────────┐
                       │   LA BASE: TEQUIO (Premio General)   │
                       │  • Cuentas + CLABEs en DynamoDB      │
                       │  • App Escritorio ("La Chicharra")   │
                       │  • App Teléfono (PWA Comerciante)    │
                       │  • Recibos verificables Base Sepolia │
                       └──────────────▲───────────▲───────────┘
                                      │           │
                         Avisos firmados (CloudEvents estándar)
                                      │           │
          ┌───────────────────────────┴─┐       ┌─┴───────────────────────────┐
          │  BOUNTY 1: WORDPRESS        │       │  BOUNTY 2: SHOPIFY          │
          │  "Cobro Directo WooCommerce"│       │  "Cobro Directo Shopify"    │
          │  • Plugin PHP instalable    │       │  • Shopify App + Extensión  │
          │  • Su propio AWS CDK + DDB  │       │  • Su propio AWS CDK + DDB  │
          │  • Funciona solo o unido    │       │  • Funciona solo o unido    │
          └─────────────────────────────┘       └─────────────────────────────┘
```

### El recorrido de una venta en mostrador (paso a paso)
1. **Emparejar:** En la computadora abres `/desktop` (sale un QR de emparejamiento). Con el celular abres `/mobile` y lo escaneas. ¡Listo! Ya están conectados sin teclear contraseñas.
2. **Cobrar:** En el celular escribes `$0.01` y tocas **Cobrar**.
3. **Mostrar QR:** El servidor le pide a `pey` un QR CoDi real (`POST /codi/qr`) y por el walkie-talkie (WebSocket) aparece gigante en la computadora.
4. **Pagar:** El cliente escanea el QR con su app del banco (BBVA, Santander, Azteca, etc.) y acepta.
5. **Confirmar (La Chicharra):** `pey` toca nuestro timbre (Webhook firmado). Nuestro robot Lambda verifica la firma, marca la venta como `PAID` y le avisa a la computadora y al celular. La computadora **grita en voz alta**: *"¡Recibiste un centavo!"* y muestra un **PIN de 6 dígitos**.
6. **Sellar huella:** En segundo plano (sin atrasar el cobro), otro robot guarda la huella criptográfica del recibo en **Base Sepolia** (sin monto ni datos personales).
7. **Entregar:** El cajero escribe el PIN de 6 dígitos en el celular y la venta pasa a `DELIVERED` (Entregado).

### El recorrido en WordPress y Shopify
- **En WordPress/WooCommerce:** El cliente elige *"Pagar con CoDi"* en el carrito → aparece el QR → paga desde su banco → `pey` toca el timbre de nuestro servidor AWS → el servidor le avisa a WordPress y la orden cambia sola a **Procesando / Pagada** → y manda una copia del aviso a la libreta de Tequio.
- **En Shopify:** El cliente elige *"CoDi"* en el checkout → en la página de gracias ve el QR como imagen + enlace a la página de cobro → paga desde su banco → `pey` toca el timbre → nuestro servidor AWS le dice a Shopify `orderMarkAsPaid` → la orden queda **Paid** sola → y cae a la misma libreta de Tequio.

---

## 5. ¿Qué significa "Modo Mock" vs. "Modo Live"?

- **Modo `mock` (simulador local en tu PC, \$0 y sin Docker):**
  - No cobra dinero real ni necesita internet para probar.
  - Un botón **"Simular pago"** fabrica un aviso idéntico al de `pey` (con firma matemática real) para probar que todo el sistema funciona de punta a punta. Siempre muestra una etiqueta ámbar que dice **`SIMULADO`**.
- **Modo `live` (producción real con `api.pey.mx`):**
  - Genera códigos QR reales de Banxico.
  - Por seguridad, en modo demo el monto máximo está topado a **`$0.01 MXN` (1 centavo real)** para que el jurado y tú puedan probar con bancos reales sin riesgo.

---

## 6. ¿Qué hay en cada carpeta de `c:\Proyectos\hackaton-mexico-2026\`?

| Carpeta / Archivo | Qué guarda adentro | ¿Ya está listo? |
|---|---|---|
| `docs/research/` | Toda la investigación profunda, contratos, sitio y guion (`01` al `10`). | ✅ Listo |
| `docs/GUIA_PALITOS_Y_BOLITAS.md` | Esta guía sencilla que estás leyendo. | ✅ Listo |
| `docs/presentacion-tequio.html` | Presentación automática estilo Branch.gg con subtítulos abajo. | ✅ Listo |
| `tequio-dapp/packages/shared/` | El "diccionario común" (tipos, formatos JSON, ABI y colores) para que backend y pantallas hablen el mismo idioma. | ✅ Listo (Devin) |
| `tequio-dapp/contracts/` | El contrato `TequioRegistry.sol` para Base Sepolia y sus pruebas. | ✅ Escrito (falta correr `npm test` y desplegar) |
| `tequio-dapp/backend/` | Todos los robots Lambda en Python (cuentas, cobros, webhooks, libreta, WebSockets, relayer) y sus pruebas. | ✅ Escrito (falta instalar `.venv` y correr `pytest`) |
| `tequio-dapp/infra/` | El plano de LEGO en **AWS CDK** (`TequioStack`) para subir todo a Amazon. | ✅ Escrito (falta validar `cdk synth` y desplegar) |
| `tequio-dapp/scripts/` | `local_dev_runner.py` (corre AWS en tu PC sin Docker) y `estimate_aws_cost.py` (calcula costos). | ✅ Listo (costo probado) |
| `tequio-dapp/apps/` | Las 3 pantallas que ve la gente: sitio `/`, escritorio `/desktop` y celular `/mobile`. | ⏳ Pendiente (sigue ahora) |
| `bounties/pey-wordpress-plugin/` | Entregable completo del **Bounty WordPress** (\$60k): CDK + Python + Plugin PHP WooCommerce. | ⏳ Pendiente (no se creó aún) |
| `bounties/pey-shopify-app/` | Entregable completo del **Bounty Shopify** (\$60k): CDK + Python + App Shopify + Extensión. | ⏳ Pendiente (no se creó aún) |

---

## 7. ¿Cuánto cuesta correr esto en Amazon (AWS)?

Con el script real que ya corrimos (`tequio-dapp/scripts/estimate_aws_cost.py`):
- **Para la demo del hackatón (3 comercios):** **\$0.05 USD al mes** (menos de \$1 peso mexicano).
- **Para 100 comercios reales:** **\$2.27 USD al mes** (~2 centavos de dólar por comercio).
- **Para 1,000 comercios reales:** **\$60.18 USD al mes** (~6 centavos de dólar por comercio).
- *(Aparte: si montamos un sitio WordPress demo en Lightsail cuesta \$5 USD/mes; la Shopify Development Store cuesta \$0).*

---

## 8. Fechas que NO se nos pueden pasar (Hora CDMX)

1. **10 de diciembre, 23:59:** Cierre de **Postulación** en `pey.build` (registrar Proyecto **Tequio** e inscribir los **2 Bounties**).
2. **12 de diciembre, 23:59:** **Entrega final** (Demo Pública, video `<=3 min` con pago real de `$0.01 MXN`, descripción `<=500` palabras, instrucciones `<=1000` palabras y declaración de trabajo previo).
3. **14 de diciembre:** Anuncio de ganadores.

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../../README.md)

