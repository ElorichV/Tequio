# Tequio Android

Aplicación nativa ligera para Android (Kotlin + Jetpack Compose + Material 3) conectada a los contratos congelados de `packages/shared/` y `backend/routes.json`.

## Qué incluye

- **Acceso y emparejamiento:** login con usuario/PIN (`POST /api/auth/login`, con botón opcional de rellenado demo `rosa` / `123456`) o vinculación por código de 8 caracteres y escáner QR nativo (`POST /api/auth/pair/complete`). El token se guarda en `EncryptedSharedPreferences`.
- **Cobrar (caja rápida):** chips rápidos (`$0.01`, `$10`, `$25`, `$50`), concepto, `CODI_QR` o `CODI_PN`, QR en pantalla, estado en vivo vía WebSocket (`POST /api/auth/ws-ticket`) con reconexión automática, voz `es-MX` opcional (TextToSpeech nativo) y botón `Simular pago` solo en modo `mock` con badge `SIMULADO`.
- **Entregar (PIN OTP):** lista de ventas `PAID` pendientes, validación de 6 dígitos (`POST /api/sales/{saleId}/deliver`) y enlace directo a BaseScan.
- **La Libreta:** registro de `CASH_IN` y `CASH_OUT` (`POST /api/ledger/cash`), resumen del día (`GET /api/ledger/summary`) con desglose omnicanal (POS, WordPress, Shopify, Efectivo) y barra **Cuenta Nivel 2 Bis en UDIs**.
- **Cuentas y Verificador:** cuentas bancarias (`GET /api/bank-accounts`, solo últimos 4 dígitos), canales conectados (`GET /api/channels`), escáner verificador de QR, control de voz y cambio rápido de URL del servidor.

## Requisitos

- JDK 17
- Android SDK 35 (Android Studio o `cmdline-tools` con `platforms;android-35` y `build-tools;35.0.0`)
- Dispositivo Android 8.0+ (`minSdk 26`) o emulador

## Compilar y correr pruebas

En Linux / macOS:

```bash
cd tequio-dapp/apps/android
./gradlew testDebugUnitTest assembleDebug
```

En Windows (PowerShell o Git Bash):

```powershell
cd C:\Proyectos\hackaton-mexico-2026\tequio-dapp\apps\android
.\gradlew.bat testDebugUnitTest assembleDebug
```

El APK queda en:

`app/build/outputs/apk/debug/app-debug.apk`

## Instalar por USB (`adb install`)

1. Activa **Depuración USB** en el celular Android (Ajustes > Opciones de desarrollador).
2. Conecta el teléfono por USB y verifica:

```bash
adb devices
```

3. Instala el APK:

```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

## Conectar al servidor

### 1. Emulador Android con `local_dev_runner.py`

Inicia el runner en tu PC:

```bash
python tequio-dapp/scripts/local_dev_runner.py
```

La app trae por defecto `http://10.0.2.2:8000` (REST) y deriva automáticamente `ws://10.0.2.2:8001/?ticket=<ticket>` (WebSocket). No necesitas cambiar nada.

### 2. Celular físico en la misma red Wi-Fi (LAN)

1. Inicia el runner escuchando en todas las interfaces de tu PC (o usa `adb reverse` por USB):
   - Opción USB sin tocar firewall:
     ```bash
     adb reverse tcp:8000 tcp:8000
     adb reverse tcp:8001 tcp:8001
     ```
     y en la app toca **Servidor / URL** y pon `http://127.0.0.1:8000`.
   - Opción Wi-Fi: toca **Servidor / URL** y pon `http://<IP-de-tu-PC>:8000` (el WebSocket apunta solo al puerto `:8001`).

### 3. Producción (CloudFront + API Gateway WebSocket)

Toca **Servidor / URL** en la esquina superior derecha:
- **URL REST (API):** `https://<tu-dominio-cloudfront>`
- **URL WebSocket (opcional):** `wss://<tu-ws-api>.execute-api.us-east-1.amazonaws.com/prod` (si se deja vacía, usa `wss://<tu-dominio>/prod`).
