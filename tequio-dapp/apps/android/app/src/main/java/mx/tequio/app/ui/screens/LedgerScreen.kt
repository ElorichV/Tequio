package mx.tequio.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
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
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import mx.tequio.app.TequioUiState
import mx.tequio.app.ui.components.PrimaryButton
import mx.tequio.app.ui.components.TequioCard
import mx.tequio.app.ui.theme.TequioColors
import mx.tequio.app.util.Formatters
import java.util.Locale

@Composable
fun LedgerScreen(
    ui: TequioUiState,
    onAddCash: (type: String, amount: String, note: String) -> Unit,
    onRefresh: () -> Unit
) {
    var cashType by remember { mutableStateOf("CASH_IN") }
    var cashAmount by remember { mutableStateOf("") }
    var cashNote by remember { mutableStateOf("") }
    val uriHandler = LocalUriHandler.current

    val summary = ui.ledger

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
            Text("La Libreta del día", fontWeight = FontWeight.Bold, fontSize = 18.sp)
            TextButton(onClick = onRefresh) {
                Text("Actualizar", color = TequioColors.Nopal, fontWeight = FontWeight.Bold)
            }
        }

        if (summary != null) {
            TequioCard {
                Text("Neto hoy (${summary.date})", fontSize = 13.sp, color = TequioColors.Gris)
                Text(
                    text = Formatters.formatMxn(summary.netTotalCents),
                    fontSize = 28.sp,
                    fontWeight = FontWeight.ExtraBold,
                    color = TequioColors.Carbon
                )
                HorizontalDivider(color = TequioColors.Borde)
                SummaryRow("CoDi mostrador (POS)", "${Formatters.formatMxn(summary.byChannel.pos.codiCents)} (${summary.byChannel.pos.count})")
                SummaryRow("CoDi WordPress", "${Formatters.formatMxn(summary.byChannel.wordpress.codiCents)} (${summary.byChannel.wordpress.count})")
                SummaryRow("CoDi Shopify", "${Formatters.formatMxn(summary.byChannel.shopify.codiCents)} (${summary.byChannel.shopify.count})")
                SummaryRow("Efectivo entrada", Formatters.formatMxn(summary.cashInCents))
                SummaryRow("Efectivo salida", Formatters.formatMxn(summary.cashOutCents))
                if (summary.simulatedCents > 0) {
                    SummaryRow("Simulado (fuera de libreta)", Formatters.formatMxn(summary.simulatedCents))
                }
            }

            // Barra Nivel 2 Bis en UDIs
            val n2 = summary.nivel2Bis
            val progress = Formatters.nivel2BisProgress(n2.monthDigitalCents, n2.capDigitalUdis, n2.udiValueMxn)
            TequioCard {
                Text("Cuenta Nivel 2 Bis (digital mensual)", fontWeight = FontWeight.Bold, fontSize = 15.sp)
                LinearProgressIndicator(
                    progress = { progress.ratio },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(10.dp)
                        .clip(RoundedCornerShape(999.dp)),
                    color = if (progress.ratio > 0.85f) TequioColors.Rosa else TequioColors.Nopal,
                    trackColor = TequioColors.Borde
                )
                Text(
                    text = String.format(
                        Locale("es", "MX"),
                        "%.1f / %,d UDIs digitales (%s este mes)",
                        progress.usedUdis,
                        progress.capUdis,
                        Formatters.formatMxn(n2.monthDigitalCents)
                    ),
                    fontSize = 13.sp,
                    color = TequioColors.Gris
                )
                Text(
                    text = "Reputación on-chain: ${summary.reputation.onchainReceipts} pagos · ${summary.reputation.onchainDeliveries} entregas",
                    fontSize = 12.sp,
                    color = TequioColors.Nopal,
                    fontWeight = FontWeight.SemiBold
                )
            }

            TequioCard {
                Text("Factura Global CFDI 4.0 (Público en General)", fontWeight = FontWeight.Bold, fontSize = 15.sp)
                Text(
                    "Exporta los tickets PUBLICO_EN_GENERAL listos para SAT (RFC XAXX010101000, Régimen 616, Uso S01, FormaPago 03).",
                    fontSize = 12.sp,
                    color = TequioColors.Gris
                )
                PrimaryButton(
                    text = "Exportar Corte Factura Global (CSV)",
                    onClick = {
                        val base = ui.apiBaseUrl.trimEnd('/')
                        uriHandler.openUri("$base/api/reports/factura-global?format=csv")
                    }
                )
            }
        }

        // Apunte rápido de efectivo
        TequioCard {
            Text("Anotar efectivo", fontWeight = FontWeight.Bold, fontSize = 16.sp)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = cashType == "CASH_IN",
                    onClick = { cashType = "CASH_IN" },
                    label = { Text("+ Entrada") }
                )
                FilterChip(
                    selected = cashType == "CASH_OUT",
                    onClick = { cashType = "CASH_OUT" },
                    label = { Text("− Salida / Gasto") }
                )
            }
            OutlinedTextField(
                value = cashAmount,
                onValueChange = { cashAmount = it.filter { ch -> ch.isDigit() || ch == '.' }.take(9) },
                label = { Text("Monto MXN") },
                prefix = { Text("$") },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                modifier = Modifier.fillMaxWidth()
            )
            OutlinedTextField(
                value = cashNote,
                onValueChange = { cashNote = it.take(80) },
                label = { Text("Nota (ej. Pan dulce o cambio)") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )
            PrimaryButton(
                text = if (ui.isLoading) "Guardando…" else if (cashType == "CASH_IN") "Guardar entrada" else "Guardar salida",
                enabled = !ui.isLoading && cashAmount.isNotBlank(),
                containerColor = if (cashType == "CASH_IN") TequioColors.Nopal else TequioColors.Rosa,
                onClick = {
                    onAddCash(cashType, cashAmount, cashNote)
                    cashAmount = ""
                    cashNote = ""
                }
            )
        }

        if (summary != null && summary.recentItems.isNotEmpty()) {
            TequioCard {
                Text("Movimientos recientes", fontWeight = FontWeight.Bold, fontSize = 15.sp)
                summary.recentItems.take(12).forEach { item ->
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(item.label.ifBlank { item.channel }, fontWeight = FontWeight.SemiBold, fontSize = 14.sp)
                            Text("${item.channel} · ${Formatters.statusLabel(item.status)}", fontSize = 12.sp, color = TequioColors.Gris)
                        }
                        Text(
                            text = (if (item.status == "CASH_OUT") "−" else "+") + Formatters.formatMxn(item.amountCents),
                            fontWeight = FontWeight.Bold,
                            color = if (item.status == "CASH_OUT") TequioColors.Error else TequioColors.Nopal
                        )
                    }
                    HorizontalDivider(color = TequioColors.Borde)
                }
            }
        }
    }
}

@Composable
private fun SummaryRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(label, fontSize = 14.sp, color = TequioColors.Gris)
        Text(value, fontSize = 14.sp, fontWeight = FontWeight.Bold, color = TequioColors.Carbon)
    }
}
