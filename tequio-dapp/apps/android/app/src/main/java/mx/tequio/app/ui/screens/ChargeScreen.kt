package mx.tequio.app.ui.screens

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import mx.tequio.app.TequioUiState
import mx.tequio.app.data.Sale
import mx.tequio.app.ui.components.PrimaryButton
import mx.tequio.app.ui.components.SecondaryButton
import mx.tequio.app.ui.components.SimulatedBanner
import mx.tequio.app.ui.components.StatusPill
import mx.tequio.app.ui.components.TequioCard
import mx.tequio.app.ui.theme.TequioColors
import mx.tequio.app.util.Formatters
import mx.tequio.app.util.QrUtils

@Composable
fun ChargeScreen(
    ui: TequioUiState,
    onCreateSale: (amount: String, concept: String, method: String, phone: String) -> Unit,
    onSimulatePayment: () -> Unit,
    onRefreshSale: () -> Unit,
    onNewSale: () -> Unit
) {
    var amount by remember { mutableStateOf("0.01") }
    var concept by remember { mutableStateOf("") }
    var method by remember { mutableStateOf("CODI_QR") }
    var phone by remember { mutableStateOf("") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        val active = ui.activeSale
        if (active != null) {
            ActiveSaleCard(
                sale = active,
                apiBaseUrl = ui.apiBaseUrl,
                isLoading = ui.isLoading,
                onSimulatePayment = onSimulatePayment,
                onRefreshSale = onRefreshSale,
                onNewSale = onNewSale
            )
        } else {
            TequioCard {
                Text("Nuevo cobro CoDi", fontWeight = FontWeight.Bold, fontSize = 18.sp)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(
                        selected = method == "CODI_QR",
                        onClick = { method = "CODI_QR" },
                        label = { Text("QR en pantalla") }
                    )
                    FilterChip(
                        selected = method == "CODI_PN",
                        onClick = { method = "CODI_PN" },
                        label = { Text("Push al celular") }
                    )
                }

                OutlinedTextField(
                    value = amount,
                    onValueChange = { amount = it.filter { ch -> ch.isDigit() || ch == '.' }.take(9) },
                    label = { Text("Monto MXN") },
                    prefix = { Text("$") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    modifier = Modifier.fillMaxWidth()
                )

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    listOf("0.01" to "$0.01", "10.00" to "$10", "25.00" to "$25", "50.00" to "$50").forEach { (valStr, lbl) ->
                        FilterChip(
                            selected = amount == valStr,
                            onClick = { amount = valStr },
                            label = { Text(lbl, fontWeight = FontWeight.Bold) },
                            modifier = Modifier.weight(1f)
                        )
                    }
                }

                OutlinedTextField(
                    value = concept,
                    onValueChange = { concept = it.take(40) },
                    label = { Text("Concepto (máx. 40 caracteres)") },
                    placeholder = { Text("Ej. Tamal y café") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )

                if (method == "CODI_PN") {
                    OutlinedTextField(
                        value = phone,
                        onValueChange = { phone = it.filter { ch -> ch.isDigit() }.take(10) },
                        label = { Text("Celular del cliente (10 dígitos)") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                        modifier = Modifier.fillMaxWidth()
                    )
                }

                PrimaryButton(
                    text = if (ui.isLoading) "Generando cobro…" else "Generar cobro CoDi",
                    enabled = !ui.isLoading,
                    onClick = { onCreateSale(amount, concept, method, phone) }
                )
            }
        }
    }
}

@Composable
private fun ActiveSaleCard(
    sale: Sale,
    apiBaseUrl: String,
    isLoading: Boolean,
    onSimulatePayment: () -> Unit,
    onRefreshSale: () -> Unit,
    onNewSale: () -> Unit
) {
    val uriHandler = LocalUriHandler.current
    val isPaid = sale.status == "PAID" || sale.status == "PAID_LATE" || sale.status == "DELIVERED"
    val pillColors = when {
        isPaid -> TequioColors.NopalSuave to TequioColors.Nopal
        sale.status == "PENDING" -> TequioColors.AmbarFondo to TequioColors.AmbarTexto
        else -> TequioColors.ErrorFondo to TequioColors.Error
    }

    TequioCard(
        borderColor = if (isPaid) TequioColors.Nopal else TequioColors.Borde
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = Formatters.formatMxn(sale.amountCents),
                fontSize = 26.sp,
                fontWeight = FontWeight.ExtraBold,
                color = TequioColors.Carbon
            )
            StatusPill(
                text = Formatters.statusLabel(sale.status),
                background = pillColors.first,
                contentColor = pillColors.second
            )
        }

        Text("${sale.concept} · Ref. ${sale.numRef}", fontSize = 15.sp, color = TequioColors.Gris)

        if (sale.mode == "mock" || sale.simulated) {
            SimulatedBanner("SIMULADO · Este QR es de prueba y no mueve dinero real")
        }

        if (sale.method == "CODI_QR" && sale.status == "PENDING") {
            val bitmap = remember(sale.qrImage, sale.qrString) {
                QrUtils.decodeBase64Image(sale.qrImage)
                    ?: sale.qrString?.let { QrUtils.generateQrBitmap(it, 512) }
            }
            if (bitmap != null) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(Color.White, RoundedCornerShape(10.dp))
                        .padding(12.dp),
                    contentAlignment = Alignment.Center
                ) {
                    Image(
                        bitmap = bitmap.asImageBitmap(),
                        contentDescription = "Código QR de CoDi",
                        modifier = Modifier.size(230.dp)
                    )
                }
            }
            Text(
                "El cliente escanea con la app de su banco. Esta pantalla avisa sola al confirmarse.",
                fontSize = 13.sp,
                color = TequioColors.Gris
            )
        } else if (sale.method == "CODI_PN" && sale.status == "PENDING") {
            Text(
                "Notificación CoDi enviada al banco del cliente. Esperando confirmación…",
                fontSize = 14.sp,
                color = TequioColors.Gris
            )
        }

        if (isPaid && !sale.deliveryOtp.isNullOrBlank()) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(TequioColors.NopalSuave, RoundedCornerShape(10.dp))
                    .padding(14.dp),
                contentAlignment = Alignment.Center
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("PIN OTP DE ENTREGA", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = TequioColors.Nopal)
                    Text(
                        text = sale.deliveryOtp,
                        fontSize = 32.sp,
                        fontWeight = FontWeight.ExtraBold,
                        fontFamily = FontFamily.Monospace,
                        letterSpacing = 4.sp,
                        color = TequioColors.Nopal
                    )
                }
            }
        }

        if (isPaid && !sale.ticketFolio.isNullOrBlank()) {
            val base = apiBaseUrl.trimEnd('/')
            val fullTicketUrl = if (!sale.ticketUrl.isNullOrBlank()) {
                "$base${sale.ticketUrl}&view=html"
            } else {
                "$base/api/tickets/${sale.ticketFolio}?token=${sale.ticketToken ?: ""}&view=html"
            }
            val ticketQr = remember(fullTicketUrl) { QrUtils.generateQrBitmap(fullTicketUrl, 360) }
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Color(0xFFE6F4F1), RoundedCornerShape(10.dp))
                    .padding(14.dp)
            ) {
                Column(
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        "TICKET DIGITAL ${sale.ticketFolio}",
                        fontSize = 13.sp,
                        fontWeight = FontWeight.ExtraBold,
                        color = TequioColors.Nopal
                    )
                    Text(
                        text = buildString {
                            append("Estado: ${sale.fiscalStatus ?: "PUBLICO_EN_GENERAL"}")
                            if (!sale.last4Clabe.isNullOrBlank()) append(" · CLABE •••• ${sale.last4Clabe}")
                            if (!sale.trackingKey.isNullOrBlank()) append("\nRastreo SPEI: ${sale.trackingKey}")
                        },
                        fontSize = 12.sp,
                        color = TequioColors.Carbon
                    )
                    if (ticketQr != null) {
                        Image(
                            bitmap = ticketQr.asImageBitmap(),
                            contentDescription = "QR de Autofacturación CFDI 4.0",
                            modifier = Modifier.size(150.dp)
                        )
                    }
                    Text(
                        "Comprobante digital de operación y pago CoDi verificado. No sustituye un CFDI timbrado; escanea el QR para solicitar tu factura CFDI 4.0.",
                        fontSize = 11.sp,
                        color = TequioColors.Gris
                    )
                    PrimaryButton(
                        text = "Facturar este ticket (CFDI 4.0)",
                        onClick = { uriHandler.openUri(fullTicketUrl) }
                    )
                    SecondaryButton(
                        text = "Verificar en CEP Banxico",
                        onClick = { uriHandler.openUri("https://www.banxico.org.mx/cep/") }
                    )
                }
            }
        }

        if (sale.overpaymentCount > 0) {
            SimulatedBanner("Llegaron ${sale.overpaymentCount} pago(s) adicionales al mismo QR. Revisa devolución manual.")
        }

        if (sale.status == "PENDING" && sale.mode == "mock") {
            PrimaryButton(
                text = if (isLoading) "Simulando…" else "Simular pago (SIMULADO)",
                enabled = !isLoading,
                containerColor = TequioColors.Rosa,
                onClick = onSimulatePayment
            )
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            if (sale.status == "PENDING") {
                SecondaryButton(
                    text = "Actualizar estado",
                    onClick = onRefreshSale,
                    modifier = Modifier.weight(1f)
                )
            }
            PrimaryButton(
                text = "Nuevo cobro",
                onClick = onNewSale,
                modifier = Modifier.weight(1f)
            )
        }
    }
}
