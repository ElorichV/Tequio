[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Tequio: La Base

Backend, contrato y contratos compartidos de Tequio. Los frontends (`apps/site`, `apps/desktop` y la app nativa Android) se construyen encima de `packages/shared` y del runner local.

| Carpeta | Qué contiene |
|---|---|
| `packages/shared/` | Tipos TypeScript (`src/`), JSON Schemas (`schemas/`), ABI (`abi/`), tokens de diseño (`tokens.css`, `tailwind.preset.cjs`) |
| `backend/` | Lambdas Python 3.12 (`handlers/`), lógica (`tequio/`), rutas (`routes.json`), pruebas pytest + moto |
| `contracts/` | `TequioRegistry.sol`, pruebas Hardhat, despliegue a Base Sepolia, exportación del ABI |
| `infra/` | `TequioStack` en CDK Python |
| `scripts/` | `local_dev_runner.py` y `estimate_aws_cost.py` |

## Requisitos

- Python 3.12
- Node.js 22 o mayor (Hardhat 2.28 ya no corre en Node 20)
- AWS CDK CLI 2.x (`npm i -g aws-cdk`) solo para `cdk synth` o `cdk deploy`

```bash
# desde la raíz del repo
python3.12 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r tequio-dapp/backend/requirements-dev.txt
```

## Un solo comando para los frontends

```bash
python tequio-dapp/scripts/local_dev_runner.py
```

- REST: `http://localhost:8000` (mismas rutas que API Gateway, ver `backend/routes.json`)
- WebSocket: `ws://localhost:8001/?ticket=<ticket>`; el ticket sale de `POST /api/auth/ws-ticket` y es de un solo uso (60 s)
- Cuenta demo `puesto-rosa-01`, usuario `rosa`, PIN `123456` o el de `DEMO_OWNER_PIN`
- DynamoDB y SSM en memoria con moto; al reiniciar se borra todo
- CORS abierto para `http://localhost:*`
- Conciliación cada 15 s y relayer cada 10 s

Modo `live` (cobros reales, usa `$0.01 MXN`):

```bash
PEY_MODE=live PEY_API_KEY=... PEY_BANK_ACCOUNT_ID=... python tequio-dapp/scripts/local_dev_runner.py
```

En `live` local, pey no puede llamar a `localhost`; la conciliación consulta `GET /transaction/codi/qr/{id}` cada 15 s y marca el pago. El tope por venta es 1 centavo salvo que pases `--demo-max-cents`.

### Flujo mínimo para probar una pantalla

```bash
TOKEN=$(curl -s -XPOST localhost:8000/api/auth/login -d '{"loginHandle":"rosa","pin":"123456"}' | python -c "import sys,json;print(json.load(sys.stdin)['sessionToken'])")
curl -s -XPOST localhost:8000/api/sales -H "authorization: Bearer $TOKEN" -d '{"amountCents":1,"concept":"Tamal","method":"CODI_QR"}'
curl -s -XPOST localhost:8000/api/demo/simulate-payment -H "authorization: Bearer $TOKEN" -d '{"saleId":"<saleId>"}'
curl -s localhost:8000/api/ledger/summary -H "authorization: Bearer $TOKEN"
```

`simulate-payment` firma un webhook con Standard Webhooks y lo pasa por la misma verificación que un webhook real. En `mock` siempre está disponible; en `live` solo con `ALLOW_DEMO_SIMULATION=true`, marca la venta `simulated: true` y no suma a la libreta real.

## Endpoints

| Ruta | Rol mínimo | Notas |
|---|---|---|
| `POST /api/accounts` | público si `ALLOW_SIGNUP=true` | crea cuenta y dueño |
| `POST /api/auth/login` | público | bloqueo de 15 min tras 5 PIN fallidos |
| `POST /api/auth/pair/start` / `complete` | OWNER / público | vincula cajero o auditor con código de 8 caracteres (120 s) |
| `POST /api/auth/ws-ticket`, `GET /api/me`, `POST /api/auth/logout` | cualquier sesión | |
| `GET /api/health`, `GET /api/public/stats` | público | stats sin montos |
| `POST /api/sales`, `GET /api/sales?date=`, `GET /api/sales/{id}` | CASHIER (lectura: AUDITOR) | `numRef` siempre de 6 dígitos |
| `POST /api/sales/{id}/deliver` | CASHIER | OTP de 6 dígitos, 5 intentos |
| `POST /api/ledger/cash`, `GET /api/ledger/summary`, `GET /api/ledger/alerts` | CASHIER / AUDITOR | |
| `GET/POST /api/bank-accounts`, `POST /api/bank-accounts/{id}/refresh` | OWNER (lectura: todos) | solo se guardan los últimos 4 dígitos |
| `GET/PUT /api/credentials/pey` | OWNER | la llave va a SSM SecureString |
| `GET/POST /api/channels`, `POST /api/channels/ingest/{channelId}` | OWNER / firma | CloudEvents firmados de WordPress o Shopify |
| `POST /api/webhooks/pey/{accountId}`, `POST /api/webhooks/pey` | firma Standard Webhooks | el segundo usa `DEMO_ACCOUNT_ID` |
| `POST /api/demo/simulate-payment` | CASHIER | ver arriba |

Estados de venta: `PENDING`, `PAID`, `PAID_LATE`, `AMOUNT_MISMATCH`, `EXPIRED`, `DELIVERED`, `FAILED`. Un segundo pago al mismo QR no cambia el estado: suma `overpaymentCount` y crea una alerta `OVERPAYMENT`. Eventos WebSocket en `packages/shared/src/ws.ts`.

## Pruebas

```bash
cd tequio-dapp/backend && python -m pytest -q tests
cd tequio-dapp/contracts && npm install && npm test && npm run build    # build exporta el ABI a packages/shared
cd tequio-dapp/packages/shared && npm install && npm run typecheck
```

## Infraestructura

```bash
cd tequio-dapp/infra
pip install -r requirements.txt
cdk synth                                   # no requiere credenciales
./build_relayer_layer.sh                    # solo si el relayer va a firmar en Base Sepolia
cdk deploy -c peyMode=live -c registryAddress=0x...
python ../scripts/estimate_aws_cost.py --cdk-out cdk.out
```

Después del despliegue, los secretos se cargan en SSM (nunca en el repo):

- `/tequio/accounts/<accountId>/pey/api-key` y `/pey/webhook-secret`
- `/tequio/app/relayer-private-key` (llave de testnet)

El webhook de pey apunta a `https://<SiteUrl>/api/webhooks/pey/<accountId>`. CloudFront sirve `/` y `/desktop` desde S3 y manda `/api/*` al HTTP API; si existen `apps/*/dist`, `cdk deploy` los sube.

## Contrato

`TequioRegistry` guarda solo huellas: `saleHash = keccak256("POS:<saleId>")`, `peyTxHash`, `merchantIdHash`, compromiso del monto con sal y compromiso del OTP. Nunca montos, CLABEs ni datos personales. Si la red o el RPC fallan, la venta ya está pagada y el relayer reintenta desde la outbox hasta 8 veces.

```bash
cd tequio-dapp/contracts
RELAYER_PRIVATE_KEY=0x... npm run deploy:base-sepolia
```

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

