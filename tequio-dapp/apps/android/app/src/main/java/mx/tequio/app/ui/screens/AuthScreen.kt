package mx.tequio.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import mx.tequio.app.TequioUiState
import mx.tequio.app.ui.components.FeedbackBanner
import mx.tequio.app.ui.components.PrimaryButton
import mx.tequio.app.ui.components.QrScannerDialog
import mx.tequio.app.ui.components.SecondaryButton
import mx.tequio.app.ui.components.SimulatedBanner
import mx.tequio.app.ui.components.TequioCard
import mx.tequio.app.ui.theme.TequioColors
import mx.tequio.app.util.Formatters

@Composable
fun AuthScreen(
    ui: TequioUiState,
    onLogin: (String, String) -> Unit,
    onPair: (String) -> Unit,
    onOpenServerConfig: () -> Unit,
    onDismissFeedback: () -> Unit
) {
    var mode by remember { mutableStateOf("login") } // login | pair
    var handle by remember { mutableStateOf("") }
    var pin by remember { mutableStateOf("") }
    var pairCode by remember { mutableStateOf("") }
    var showScanner by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        Spacer(Modifier.height(12.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text("Tequio", fontSize = 30.sp, fontWeight = FontWeight.ExtraBold, color = TequioColors.Carbon)
                Text("Caja CoDi + Libreta del día", fontSize = 14.sp, color = TequioColors.Gris)
            }
            TextButton(onClick = onOpenServerConfig) {
                Text("Servidor", color = TequioColors.Rosa, fontWeight = FontWeight.Bold)
            }
        }

        Text("Conectado a: ${ui.apiBaseUrl}", fontSize = 12.sp, color = TequioColors.Gris)

        if (ui.serverMode == "mock") {
            SimulatedBanner("Servidor en modo SIMULADO (mock)")
        }

        FeedbackBanner(ui.errorMessage, ui.infoMessage, onDismissFeedback)

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(
                selected = mode == "login",
                onClick = { mode = "login" },
                label = { Text("Iniciar sesión") }
            )
            FilterChip(
                selected = mode == "pair",
                onClick = { mode = "pair" },
                label = { Text("Vincular caja (QR / 8 letras)") }
            )
        }

        if (mode == "login") {
            TequioCard {
                Text("Acceso con usuario y PIN", fontWeight = FontWeight.Bold, fontSize = 16.sp)
                OutlinedTextField(
                    value = handle,
                    onValueChange = { handle = it },
                    label = { Text("Usuario (ej. rosa)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                OutlinedTextField(
                    value = pin,
                    onValueChange = { pin = it.filter { ch -> ch.isDigit() }.take(12) },
                    label = { Text("PIN") },
                    singleLine = true,
                    visualTransformation = PasswordVisualTransformation(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword),
                    modifier = Modifier.fillMaxWidth()
                )
                PrimaryButton(
                    text = if (ui.isLoading) "Entrando…" else "Entrar a mi negocio",
                    enabled = !ui.isLoading,
                    onClick = { onLogin(handle, pin) }
                )
                SecondaryButton(
                    text = "Rellenar demo (rosa / 123456)",
                    enabled = !ui.isLoading,
                    onClick = {
                        handle = "rosa"
                        pin = "123456"
                    }
                )
            }
        } else {
            TequioCard {
                Text("Vincular dispositivo", fontWeight = FontWeight.Bold, fontSize = 16.sp)
                Text(
                    "Escanea el QR de vinculación desde el mostrador o escribe el código de 8 caracteres.",
                    fontSize = 13.sp,
                    color = TequioColors.Gris
                )
                OutlinedTextField(
                    value = pairCode,
                    onValueChange = { pairCode = it.uppercase().filter { ch -> ch.isLetterOrDigit() }.take(8) },
                    label = { Text("Código de 8 caracteres") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                PrimaryButton(
                    text = if (ui.isLoading) "Vinculando…" else "Vincular ahora",
                    enabled = !ui.isLoading && pairCode.length == 8,
                    onClick = { onPair(pairCode) }
                )
                SecondaryButton(
                    text = "Escanear QR con cámara",
                    enabled = !ui.isLoading,
                    onClick = { showScanner = true }
                )
            }
        }
    }

    if (showScanner) {
        QrScannerDialog(
            title = "Escanear QR de vinculación",
            onResult = { scanned ->
                showScanner = false
                val extracted = Formatters.extractPairCode(scanned)
                if (extracted != null) {
                    pairCode = extracted
                    onPair(extracted)
                } else {
                    pairCode = scanned.trim().take(8).uppercase()
                }
            },
            onDismiss = { showScanner = false }
        )
    }
}
