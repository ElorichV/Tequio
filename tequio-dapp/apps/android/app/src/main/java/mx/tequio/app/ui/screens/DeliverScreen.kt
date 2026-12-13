package mx.tequio.app.ui.screens

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import mx.tequio.app.TequioUiState
import mx.tequio.app.data.Sale
import mx.tequio.app.ui.components.PrimaryButton
import mx.tequio.app.ui.components.SecondaryButton
import mx.tequio.app.ui.components.StatusPill
import mx.tequio.app.ui.components.TequioCard
import mx.tequio.app.ui.theme.TequioColors
import mx.tequio.app.util.Formatters

@Composable
fun DeliverScreen(
    ui: TequioUiState,
    onDeliver: (saleId: String, otp: String) -> Unit,
    onRefresh: () -> Unit
) {
    val paidPending = ui.sales.filter { it.status == "PAID" || it.status == "PAID_LATE" }
    val delivered = ui.sales.filter { it.status == "DELIVERED" }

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
            Text("Entregas pendientes (${paidPending.size})", fontWeight = FontWeight.Bold, fontSize = 18.sp)
            TextButton(onClick = onRefresh) {
                Text("Actualizar", color = TequioColors.Nopal, fontWeight = FontWeight.Bold)
            }
        }

        if (paidPending.isEmpty()) {
            TequioCard {
                Text("Sin ventas pagadas por entregar hoy.", color = TequioColors.Gris)
                SecondaryButton(text = "Buscar ventas de hoy", onClick = onRefresh)
            }
        } else {
            paidPending.forEach { sale ->
                PendingDeliveryCard(
                    sale = sale,
                    isLoading = ui.isLoading,
                    onDeliver = onDeliver
                )
            }
        }

        if (delivered.isNotEmpty()) {
            Text("Entregadas hoy (${delivered.size})", fontWeight = FontWeight.Bold, fontSize = 16.sp)
            delivered.take(10).forEach { sale ->
                DeliveredSaleCard(sale)
            }
        }
    }
}

@Composable
private fun PendingDeliveryCard(
    sale: Sale,
    isLoading: Boolean,
    onDeliver: (String, String) -> Unit
) {
    var otp by remember(sale.saleId) { mutableStateOf("") }
    val context = LocalContext.current

    TequioCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(Formatters.formatMxn(sale.amountCents), fontWeight = FontWeight.ExtraBold, fontSize = 20.sp)
            StatusPill(
                text = Formatters.statusLabel(sale.status),
                background = TequioColors.NopalSuave,
                contentColor = TequioColors.Nopal
            )
        }
        Text("${sale.concept} · Ref. ${sale.numRef}", fontSize = 14.sp, color = TequioColors.Gris)

        OutlinedTextField(
            value = otp,
            onValueChange = { otp = it.filter { ch -> ch.isDigit() }.take(6) },
            label = { Text("PIN OTP de 6 dígitos") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            modifier = Modifier.fillMaxWidth()
        )

        PrimaryButton(
            text = if (isLoading) "Validando…" else "Confirmar entrega",
            enabled = !isLoading && otp.length == 6,
            onClick = { onDeliver(sale.saleId, otp) }
        )

        sale.onchain.explorerUrl?.let { url ->
            TextButton(onClick = {
                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }
            }) {
                Text("Ver recibo en BaseScan ↗", color = TequioColors.Rosa, fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
private fun DeliveredSaleCard(sale: Sale) {
    val context = LocalContext.current
    TequioCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text("${sale.concept} · Ref. ${sale.numRef}", fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                Text(Formatters.formatMxn(sale.amountCents), fontWeight = FontWeight.Bold, color = TequioColors.Nopal)
            }
            StatusPill(
                text = "Entregado",
                background = TequioColors.NopalSuave,
                contentColor = TequioColors.Nopal
            )
        }
        val link = sale.onchain.deliveryExplorerUrl ?: sale.onchain.explorerUrl
        if (!link.isNullOrBlank()) {
            TextButton(onClick = {
                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(link))) }
            }) {
                Text("Ver prueba en BaseScan ↗", color = TequioColors.Rosa, fontWeight = FontWeight.Bold)
            }
        }
    }
}
