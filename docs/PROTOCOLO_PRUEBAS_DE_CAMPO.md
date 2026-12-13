[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

# Protocolo de Pruebas de Campo en Locales Reales (Ronda 1 y Ronda 2)

Guía práctica para llevar **Tequio** (Escritorio *La Chicharra* + App Nativa Android + Sitio explicativo) a comercios reales el **domingo 6 de diciembre**, recopilar retroalimentación estructurada, iterar el **domingo/lunes**, y re-validar antes del cierre del **12 de diciembre**.

---

## 1. Checklist técnico antes de salir (5 minutos)

- [ ] **APK instalado en tu teléfono Android:**
  ```powershell
  adb install -r c:\Proyectos\hackaton-mexico-2026\tequio-dapp\apps\android\app\build\outputs\apk\debug\app-debug.apk
  ```
- [ ] **Servidores locales corriendo en tu laptop (`PEY_MODE=mock`):**
  - Terminal 1: `c:\Proyectos\hackaton-mexico-2026\.venv\Scripts\python.exe c:\Proyectos\hackaton-mexico-2026\tequio-dapp\scripts\local_dev_runner.py`
  - Terminal 2: `c:\Proyectos\hackaton-mexico-2026\.venv\Scripts\python.exe c:\Proyectos\hackaton-mexico-2026\tequio-dapp\scripts\serve_apps_local.py`
- [ ] **Conexión teléfono ↔ laptop lista (elige 1):**
  - **Opción USB (cero fallos de Wi-Fi ajeno):** `adb reverse tcp:8000 tcp:8000` y `adb reverse tcp:8001 tcp:8001`, y en la App Android poner `http://127.0.0.1:8000`.
  - **Opción Wi-Fi / Hotspot del celular:** conectar laptop al hotspot del teléfono y usar `http://<IP-de-tu-laptop>:8000` (o túnel `cloudflared tunnel --url http://localhost:3000` para enseñar la web).
- [ ] **Volumen de la laptop encendido** para que se escuche *La Chicharra* en voz alta.
- [ ] **Acceso rápido demo:** usuario `rosa`, PIN `123456`.

---

## 2. Reglas de ética y privacidad en campo

1. **Siempre en modo `mock` (`SIMULADO`):** En pruebas de calle **nunca** pidas la CLABE real, RFC, ni hagas cobros bancarios reales a los comerciantes.
2. **Transparencia:** Muestra el cintillo ámbar `SIMULADO` y explica: *"Es una simulación segura, no toca tu banco ni guarda tus datos personales"*.
3. **Registro anónimo:** Anota el giro del negocio (ej. *"Papelería"*, *"Taquería"*, *"Abarrotes"*), nunca nombres completos ni datos sensibles sin permiso explícito.

---

## 3. Guion de demostración en 90 segundos (sin jerga técnica)

1. **El dolor (15 s):** *"Cuando te pagan por transferencia con fila, ¿te da miedo que te enseñen una captura falsa o tener que abrir tu app del banco?"*
2. **El cobro desde Android (30 s):** Pide al comerciante que teclee `$10` en tu App Android de Tequio y toque **Cobrar**. En menos de 1 segundo aparece el QR gigante en la pantalla de tu laptop (mostrador).
3. **La Chicharra (20 s):** Presiona **⚡ Simular pago**. La laptop se pone en verde, canta en voz alta *"Recibiste..."* y muestra el **PIN de entrega de 6 dígitos**.
4. **La Libreta (25 s):** Enseña la pestaña **La Libreta** en Android: cómo puede anotar su efectivo en 2 toques y ver al final del día cuánto vendió en efectivo, en mostrador y (si vende en línea) en WordPress o Shopify.

---

## 4. Cuestionario estructurado (8 preguntas exactas)

Haz siempre las mismas 8 preguntas para poder comparar resultados entre comercios y entre la Ronda 1 y la Ronda 2:

1. **Claridad inicial:** *¿En los primeros 15 segundos entendiste para qué sirve?* (Sí / Más o menos / No)
2. **Confianza:** *¿El aviso por voz ("La Chicharra") te daría tranquilidad para no revisar tu app bancaria con fila?* (1 al 5)
3. **Uso real diario:** *De todo lo que viste (Cobro con voz, PIN de entrega, Libreta de efectivo, Tienda en línea), ¿qué SÍ usarías todos los días y qué NO usarías?*
4. **Fricción en Android:** *Al intentar cobrar en el teléfono, ¿qué botón te costó trabajo encontrar o qué texto no se entendió?*
5. **Qué cambiarías:** *Si mañana lo pusieras en tu mostrador, ¿qué le cambiarías o le quitarías?*
6. **Qué te facilitaría el día:** *¿Qué cosa te falta aquí para que te ahorre tiempo real al cerrar la caja en la noche?*
7. **Mostrador vs. Solo celular:** *¿Preferirías usar laptop + celular, o solo el celular en tu negocio?*
8. **Disposición a probarlo:** *Si fuera gratis de comisiones por venta (como CoDi), ¿lo probarías una semana en tu negocio?* (Sí / Tal vez / No)

---

## 5. Bitácora de Campo (para pegar métricas en el Pitch Final)

### Ronda 1 — Pruebas iniciales (6 de diciembre de 2026)

| # | Giro del comercio | Entendió en 15s | Confianza voz (1-5) | Qué SÍ usaría | Qué cambiaría / le costó trabajo | ¿Lo probaría? |
|---|---|---|---|---|---|---|
| 1 | *(ej. Papelería)* | | | | | |
| 2 | *(ej. Tienda de abarrotes)* | | | | | |
| 3 | *(ej. Cafetería / Puesto)* | | | | | |
| 4 | *(ej. Ferretería / Bazar)* | | | | | |
| 5 | | | | | | |

### Cambios aplicados tras Ronda 1 (6–7 de diciembre)
- **Cambio 1:** *(Qué reportaron varios comercios → qué modificaste en Android / Desktop).*
- **Cambio 2:** *(Qué simplificaste o agregaste).*
- **Cambio 3:** *(Validación técnica / visual).*

### Ronda 2 — Re-validación antes del cierre (8–9 de diciembre de 2026)

| # | Giro del comercio | Mejora percibida vs. Ronda 1 | Tiempo promedio de cobro | Comentario textual para citar al jurado |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

> **Cómo usarlo en el pitch (Lámina 11 / Defensa):** *"Probamos Tequio en X comercios reales (papelería, abarrotes, ...). En la Ronda 1 nos dijeron Y; ajustamos Z el lunes y en la Ronda 2 logramos que completaran un cobro simulado en N segundos sin ayuda."*

---

[![Volver al README principal](https://img.shields.io/badge/%E2%AC%85%EF%B8%8F_Volver_al_README_principal-0F766E?style=for-the-badge)](../README.md)

