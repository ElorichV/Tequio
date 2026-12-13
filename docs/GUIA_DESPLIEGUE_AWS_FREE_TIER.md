[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Guía Completa de Despliegue en AWS Free Tier (\$0 USD)

Guía paso a paso para montar **Tequio** (`TequioStack`), tus **pruebas en VPS / EC2 gratuito** y los **2 Bounties separables** (`PeyWordPressBountyStack` y `PeyShopifyBountyStack`) en una **cuenta limpia de AWS** sin gastar dinero.

---

## 1. Blindaje de \$0 USD antes de desplegar nada (5 minutos)

Tu arquitectura fue diseñada para operar **sin NAT Gateway, sin RDS, sin VPC privada y sin Secrets Manager**, usando únicamente servicios *serverless* con capa gratuita generosa:

| Servicio AWS | Capa Gratuita (Free Tier) | Qué cuesta en el Hackatón |
|---|---|---|
| **AWS Lambda (Python 3.12 ARM64)** | **1,000,000** solicitudes + 400,000 GB-s/mes *(Always Free)* | **\$0.00 USD** |
| **DynamoDB On-Demand** | **25 GB** almacenamiento + 25 WCU/RCU *(Always Free)* | **\$0.00 USD** |
| **SSM Parameter Store (Standard)** | Parámetros estándar y `SecureString` *(Always Free)* | **\$0.00 USD** |
| **Amazon S3 + CloudFront** | **1 TB** transferencia + 10M requests/mes *(Always Free)* | **\$0.00 USD** |
| **API Gateway HTTP API v2 + WS** | 1M mensajes REST + 1M mensajes WS/mes *(12 meses)* | **\$0.00 USD** |
| **EC2 `t2.micro` / `t3.micro` (VPS)** | 750 horas/mes Linux + 30 GB EBS *(12 meses)* | **\$0.00 USD** |

> **Regla de oro:** **Nunca** crees un NAT Gateway, una base RDS ni secretos en Secrets Manager (`$0.40/secreto/mes`). Todo en este proyecto usa SSM Standard (`$0`) y DynamoDB (`$0`).

### Activa tus alertas de \$1.00 USD en la Consola de AWS
1. Entra a **AWS Billing and Cost Management** → **Billing Preferences** y activa **Receive AWS Free Tier alerts** con tu correo.
2. Ve a **Budgets** → **Create budget** → **Zero spend budget** (o **Cost budget** de `\$1.00 USD` mensual con alerta al `50%` y `80%`). Así AWS te avisa de inmediato si algo se acerca a `$0.50 USD`.

---

## 2. Preparar tu cuenta y tu PC (Windows PowerShell)

### A. Crear un usuario IAM de despliegue (no uses la cuenta Root)
1. En la Consola AWS ve a **IAM** → **Users** → **Create user** (ej. `tequio-deployer`).
2. En permisos selecciona **Attach policies directly** y asigna `AdministratorAccess` temporalmente para el bootstrap/deploy del hackatón.
3. Entra al usuario → **Security credentials** → **Create access key** (tipo *Command Line Interface (CLI)*) y guarda el `Access Key ID` y `Secret Access Key`.

### B. Instalar AWS CLI v2 y AWS CDK en tu Windows
Abre PowerShell y ejecuta:

```powershell
# 1. Instalar AWS CLI v2 (si aún no lo tienes)
winget install -e --id Amazon.AWSCLI

# 2. Instalar AWS CDK CLI globalmente
npm install -g aws-cdk

# 3. Configurar credenciales en us-east-1 (región más barata y con mayor Free Tier)
aws configure
# AWS Access Key ID: <tu_key>
# AWS Secret Access Key: <tu_secret>
# Default region name: us-east-1
# Default output format: json

# 4. Verificar conexión
aws sts get-caller-identity
```

---

## 3. Desplegar Tequio (`TequioStack`) en AWS Serverless (\$0 USD)

```powershell
cd c:\Proyectos\hackaton-mexico-2026
.\.venv\Scripts\Activate.ps1

cd tequio-dapp\infra

# 1. Bootstrap (solo la primera vez en la cuenta/región)
cdk bootstrap

# 2. Validar CloudFormation en local (sin costo)
python app.py

# 3A. Desplegar en modo MOCK (ideal para pruebas con personas sin riesgo)
cdk deploy -c peyMode=mock -c allowDemoSimulation=true

# 3B. Desplegar en modo LIVE (cobros reales de $0.01 MXN para video/jurado)
# cdk deploy -c peyMode=live -c demoMaxCents=1
```

Al terminar `cdk deploy`, guarda las salidas (`Outputs`) que imprime la consola:
- `SiteUrl`: `https://dXXXXXXXX.cloudfront.net` (Sirve `/` y `/desktop/` en HTTPS gratis)
- `HttpApiUrl`: `https://xxxxxx.execute-api.us-east-1.amazonaws.com`
- `WebSocketUrl`: `wss://xxxxxx.execute-api.us-east-1.amazonaws.com/prod`
- `PeyWebhookUrl`: `https://dXXXXXXXX.cloudfront.net/api/webhooks/pey/puesto-rosa-01`

### Cargar tus claves de `pey` en SSM Parameter Store (`\$0/mes`)
```powershell
# Guardar API Key de pey (nunca en el código)
aws ssm put-parameter `
  --name "/tequio/accounts/puesto-rosa-01/pey/api-key" `
  --value "TU_PEY_API_KEY" `
  --type "SecureString" --overwrite

# En portal.pey.mx -> Desarrollador -> engrane de tu API Key:
# Pega tu PeyWebhookUrl (https://dXXXXXXXX.cloudfront.net/api/webhooks/pey/puesto-rosa-01)
# Copia el PEY_WEBHOOK_SECRET que te genera y guárdalo en SSM:
aws ssm put-parameter `
  --name "/tequio/accounts/puesto-rosa-01/pey/webhook-secret" `
  --value "whsec_TU_SECRETO_DE_PEY" `
  --type "SecureString" --overwrite
```

---

## 3.5. Publicar en cuenta fija AWS con URL gratis o dominio propio (Namecheap / GitHub Student Pack)

Tu despliegue con `cdk deploy` en tu cuenta fija de AWS ya queda **levantado 24/7 con costo `$0.00–$0.01 USD/mes`** dentro del Free Tier (gracias al Budget de `$1 USD` que activaste en el Paso 1). Tienes **3 formas** de exponer la URL pública:

### Opción 1 — URL directa de CloudFront (`$0 USD`, lista en 0 minutos)
Al terminar `cdk deploy`, AWS te entrega automáticamente una URL HTTPS válida con certificado incluido:
`https://dXXXXXXXX.cloudfront.net`
- Sirve `/` y `/desktop/`, enruta `/api/*` a Lambda y recibe webhooks reales de `pey` sin configuración extra.

### Opción 2 — Subdominio gratis sobre tu dominio actual en Namecheap (`tequio.axellinares.dev`)
No necesitas comprar otro dominio ni usar Amazon Route 53 (que cobra `$0.50 USD/mes` por zona DNS): usa el DNS gratuito de **Namecheap** sobre `axellinares.dev`:
1. En la Consola AWS abre **Certificate Manager (ACM)** y asegúrate de estar en la región **`us-east-1` (N. Virginia)** *(requisito obligatorio de CloudFront)*.
2. Haz clic en **Request a certificate** → *Request a public certificate* → escribe `tequio.axellinares.dev` → validación por **DNS validation**.
3. ACM te mostrará un **CNAME Name** y **CNAME Value** de validación. Entra a **Namecheap** → *Domain List* → `axellinares.dev` → **Manage** → **Advanced DNS** → agrega ese registro `CNAME` (en *Host* pon solo la parte antes de `.axellinares.dev`) y espera ~5 minutos a que ACM diga **Issued**.
4. En **AWS CloudFront** → tu distribución de `TequioStack` → **Edit Settings**:
   - En *Alternate domain name (CNAME)* agrega `tequio.axellinares.dev`.
   - En *Custom SSL certificate* selecciona el certificado `Issued` de ACM.
5. Vuelve a **Namecheap → Advanced DNS** y agrega el `CNAME Record` final:
   - **Type:** `CNAME Record` · **Host:** `tequio` · **Value:** `dXXXXXXXX.cloudfront.net` · **TTL:** `Automatic`.
6. Listo: en unos minutos `https://tequio.axellinares.dev` abrirá tu proyecto con candado HTTPS oficial y podrás usarlo en `portal.pey.mx` y en tu App Nativa de Android.

### Opción 3 — Dominio nuevo gratis 1 año con GitHub Student Developer Pack (Namecheap)
Si prefieres un dominio separado para el proyecto (ej. `tequio.me` o similar según disponibilidad):
1. Entra a [education.github.com/pack](https://education.github.com/pack) → busca el beneficio de **Namecheap** (dominio `.me` gratis por 1 año con privacidad WHOIS).
2. Canjea el dominio en tu cuenta de Namecheap.
3. Conecta ese dominio nuevo a CloudFront siguiendo exactamente los mismos **pasos 1 a 5 de la Opción 2** (ACM en `us-east-1` + CNAMEs en Namecheap Advanced DNS, sin Route 53) para mantener tu factura AWS en **`$0.00 USD`**.

---

## 4. Cómo montarlo en tu VPS / EC2 Free Tier (Ubuntu)

Si quieres correr **WordPress + WooCommerce demo** o el **runner en tu propio VPS / EC2** dentro del Free Tier de 12 meses:

### Opción A — Instancia EC2 Free Tier (`t2.micro` / `t3.micro` Ubuntu 24.04)
1. En **EC2** → **Launch instance**:
   - AMI: **Ubuntu Server 24.04 LTS** (*Free tier eligible*).
   - Instance type: **`t2.micro`** o **`t3.micro`** (*Free tier eligible*).
   - Storage: `20 GB gp3` (entra en los 30 GB gratis).
   - Security Group: abre **22 (SSH desde tu IP)**, **80 (HTTP)** y **443 (HTTPS)**.
2. Conéctate por SSH y prepara Python + Nginx + SSL gratis (Certbot) o Docker ligero para WordPress:

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip nginx certbot python3-certbot-nginx git
```

### Opción B — Túnel HTTPS rápido desde tu PC (para pruebas de calle este fin de semana)
Si aún no quieres montar un dominio en el VPS y solo quieres que personas prueben desde su celular este sábado/domingo en modo **`mock`**:

```powershell
# Instalar cloudflared en Windows
winget install -e --id Cloudflare.cloudflared

# Terminal 1: Backend AWS local (moto + Lambdas)
c:\Proyectos\hackaton-mexico-2026\.venv\Scripts\python.exe c:\Proyectos\hackaton-mexico-2026\tequio-dapp\scripts\local_dev_runner.py

# Terminal 2: Frontends (/ y /desktop/)
c:\Proyectos\hackaton-mexico-2026\.venv\Scripts\python.exe c:\Proyectos\hackaton-mexico-2026\tequio-dapp\scripts\serve_apps_local.py

# Terminal 3: Túnel HTTPS gratuito sin cuenta
cloudflared tunnel --url http://localhost:3000
```

> **Tip de pruebas:** `cloudflared` te da una URL `https://xxxx.trycloudflare.com` al instante. Todo corre en modo `mock` en memoria, así **no guardas datos reales de nadie** y cualquier persona puede ver el sitio y el mostrador en vivo.

### Opción C — Conectar la App Nativa de Android (`app-debug.apk`)
Ya tienes el APK compilado en `tequio-dapp\apps\android\app\build\outputs\apk\debug\app-debug.apk`.
1. **Instalar en tu teléfono por USB** (con *Depuración USB* activa):
   ```powershell
   adb install -r c:\Proyectos\hackaton-mexico-2026\tequio-dapp\apps\android\app\build\outputs\apk\debug\app-debug.apk
   ```
2. **Conectar a tu PC en local por USB (`adb reverse`):**
   ```powershell
   adb reverse tcp:8000 tcp:8000
   adb reverse tcp:8001 tcp:8001
   ```
   En la app toca **Servidor / URL** y pon `http://127.0.0.1:8000`.
3. **Conectar a AWS CloudFront en producción:**
   En la app toca **Servidor / URL** y pega tu `SiteUrl` (`https://dXXXXXXXX.cloudfront.net`) y tu `WebSocketUrl` (`wss://xxxxxx.execute-api.us-east-1.amazonaws.com/prod`).

---

## 5. Desplegar los 2 Bounties separables (`pey`)

Por regla de la **Sección 15**, cada bounty vive en su propio stack de AWS CDK (`us-east-1`), con sus propias Lambdas Python y su propia tabla DynamoDB:

### Bounty 1 — WordPress / WooCommerce (`PeyWordPressBountyStack`)
```powershell
cd c:\Proyectos\hackaton-mexico-2026\bounties\pey-wordpress-plugin\infra
cdk deploy -c peyMode=mock
# En producción real: cdk deploy -c peyMode=live
```

### Bounty 2 — Shopify App (`PeyShopifyBountyStack`)
```powershell
cd c:\Proyectos\hackaton-mexico-2026\bounties\pey-shopify-app\infra
cdk deploy -c peyMode=mock
# En producción real: cdk deploy -c peyMode=live
```

---

## 6. Apagar todo al terminar el hackatón (`$0.00 USD` garantizado)

Cuando cierren resultados (o si quieres limpiar un entorno de pruebas), borra cada stack con un solo comando para eliminar API Gateway, Lambdas, DynamoDB, S3 y CloudFront:

```powershell
cd c:\Proyectos\hackaton-mexico-2026\tequio-dapp\infra; cdk destroy
cd c:\Proyectos\hackaton-mexico-2026\bounties\pey-wordpress-plugin\infra; cdk destroy
cd c:\Proyectos\hackaton-mexico-2026\bounties\pey-shopify-app\infra; cdk destroy
```

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

