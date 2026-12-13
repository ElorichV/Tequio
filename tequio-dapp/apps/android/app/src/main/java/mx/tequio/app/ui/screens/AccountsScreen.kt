package mx.tequio.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Switch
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
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import mx.tequio.app.TequioUiState
import mx.tequio.app.ui.components.QrScannerDialog
import mx.tequio.app.ui.components.SecondaryButton
import mx.tequio.app.ui.components.StatusPill
import mx.tequio.app.ui.components.TequioCard
import mx.tequio.app.ui.theme.TequioColors
import mx.tequio.app.util.Formatters

@Composable
fun AccountsScreen(
    ui: TequioUiState,
    onRefresh: () -> Unit,
    onToggleTts: () -> Unit,
    onOpenServerConfig: () -> Unit,
    onLogout: () -> Unit
) {
    var showVerifierScanner by remember { mutableStateOf(false) }
    var lastScannedQr by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("Cuentas y Verificador", fontWeight = FontWeight.Bold, fontSize = 18.sp)
            TextButton(onClick = onRefresh) {
                Text("Actualizar", color = TequioColors.Nopal, fontWeight = FontWeight.Bold)
            }
        }

        // Perfil de la cuenta
        ui.me?.let { me ->
            TequioCard {
                Text(me.account.displayName, fontWeight = FontWeight.Bold, fontSize = 17.sp)
                Text("Cuenta: ${me.accountId} · Rol: ${me.role}", fontSize = 13.sp, color = TequioColors.Gris)
                if (me.account.businessKeyword.isNotBlank()) {
                    Text("Palabra clave de voz: \"${me.account.businessKeyword}\"", fontSize = 13.sp, color = TequioColors.Nopal)
                }
            }
        }

        // Cuentas bancarias (solo últimos 4 dígitos)
        TequioCard {
            Text("Cuentas bancarias CLABE", fontWeight = FontWeight.Bold, fontSize = 16.sp)
            if (ui.bankAccounts.isEmpty()) {
                Text("Sin cuentas registradas aún.", fontSize = 14.sp, color = TequioColors.Gris)
            } else {
                ui.bankAccounts.forEach { acc ->
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = acc.alias.ifBlank { "Cuenta bancaria" } + if (acc.isDefault) " (Principal)" else "",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 15.sp
                            )
                            Text("CLABE •••• ${acc.clabeLast4}", fontSize = 13.sp, color = TequioColors.Gris)
                        }
                        val active = acc.codiStatus == "ACTIVE"
                        StatusPill(
                            text = Formatters.bankStatusLabel(acc.codiStatus),
                            background = if (active) TequioColors.NopalSuave else TequioColors.AmbarFondo,
                            contentColor = if (active) TequioColors.Nopal else TequioColors.AmbarTexto
                        )
                    }
                    HorizontalDivider(color = TequioColors.Borde)
                }
            }
        }

        // Canales conectados (WordPress / Shopify)
        TequioCard {
            Text("Canales conectados", fontWeight = FontWeight.Bold, fontSize = 16.sp)
            if (ui.channels.isEmpty()) {
                Text("Solo mostrador (POS). Conecta WordPress o Shopify desde tu consola web.", fontSize = 13.sp, color = TequioColors.Gris)
            } else {
                ui.channels.forEach { ch ->
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text("${ch.displayName.ifBlank { ch.type }} (${ch.type})", fontWeight = FontWeight.SemiBold)
                            Text(ch.source, fontSize = 12.sp, color = TequioColors.Gris)
                        }
                        StatusPill(
                            text = if (ch.status == "ACTIVE") "Activo" else "Inactivo",
                            background = if (ch.status == "ACTIVE") TequioColors.NopalSuave else TequioColors.ErrorFondo,
                            contentColor = if (ch.status == "ACTIVE") TequioColors.Nopal else TequioColors.Error
                        )
                    }
                    HorizontalDivider(color = TequioColors.Borde)
                }
            }
        }

        // Verificador rápido de QR
        TequioCard {
            Text("Verificador de QR", fontWeight = FontWeight.Bold, fontSize = 16.sp)
            Text(
                "Escanea un QR de recibo o cobro CoDi para inspeccionar su contenido sin salir de la app.",
                fontSize = 13.sp,
                color = TequioColors.Gris
            )
            SecondaryButton(
                text = "Abrir escáner QR",
                onClick = { showVerifierScanner = true }
            )
            lastScannedQr?.let { raw ->
                Text("Último QR leído:", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TequioColors.Nopal)
                Text(raw, fontSize = 13.sp, color = TequioColors.Carbon)
            }
        }

        // Ajustes locales (Voz + Servidor + Cerrar sesión)
        TequioCard {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("La Chicharra (voz es-MX)", fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                    Text("Anuncia pagos confirmados en voz alta", fontSize = 12.sp, color = TequioColors.Gris)
                }
                Switch(checked = ui.ttsEnabled, onCheckedChange = { onToggleTts() })
            }
            HorizontalDivider(color = TequioColors.Borde)
            Text("Servidor: ${ui.apiBaseUrl}", fontSize = 13.sp, color = TequioColors.Gris)
            SecondaryButton(text = "Cambiar URL del servidor", onClick = onOpenServerConfig)
            SecondaryButton(text = "Cerrar sesión", onClick = onLogout)
        }
    }

    if (showVerifierScanner) {
        QrScannerDialog(
            title = "Verificar código QR",
            onResult = { text ->
                showVerifierScanner = false
                lastScannedQr = text
            },
            onDismiss = { showVerifierScanner = false }
        )
    }
}
