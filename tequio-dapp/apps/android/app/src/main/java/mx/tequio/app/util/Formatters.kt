package mx.tequio.app.util

import java.math.BigDecimal
import java.math.RoundingMode
import java.net.URI
import java.text.NumberFormat
import java.util.Locale

object Formatters {
    private val MX_LOCALE = Locale("es", "MX")
    private val PAIR_CODE_REGEX = Regex("^[A-Za-z0-9]{8}$")
    private val PAIR_QUERY_REGEX = Regex("(?:pairCode|code)=([A-Za-z0-9]{8})", RegexOption.IGNORE_CASE)

    fun formatMxn(cents: Int): String {
        val mxn = BigDecimal(cents).divide(BigDecimal(100), 2, RoundingMode.HALF_UP)
        val nf = NumberFormat.getNumberInstance(MX_LOCALE).apply {
            minimumFractionDigits = 2
            maximumFractionDigits = 2
        }
        return "$${nf.format(mxn)} MXN"
    }

    /** Convierte entrada del usuario ("0.01", "25", "150.50") a centavos enteros; null si inválida. */
    fun parseMxnToCents(input: String): Int? {
        val clean = input.trim().replace("$", "").replace(",", "")
        if (clean.isEmpty()) return null
        return try {
            val bd = BigDecimal(clean)
            if (bd <= BigDecimal.ZERO) return null
            val cents = bd.multiply(BigDecimal(100)).setScale(0, RoundingMode.HALF_UP)
            val intVal = cents.intValueExact()
            if (intVal in 1..100_000_000) intVal else null
        } catch (_: Exception) {
            null
        }
    }

    fun normalizeBaseUrl(raw: String): String {
        val trimmed = raw.trim().trimEnd('/')
        if (trimmed.isEmpty()) return "http://10.0.2.2:8000"
        return if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
            trimmed
        } else {
            "https://$trimmed"
        }
    }

    /**
     * Deriva la URL de WebSocket a partir de la URL REST y un override opcional:
     * - Local runner (:8000) -> ws://<host>:8001/?ticket=<ticket>
     * - Producción (https) -> wss://<host>/prod?ticket=<ticket>
     */
    fun buildWsUrl(apiBaseUrl: String, wsOverride: String, ticket: String): String {
        val encodedTicket = java.net.URLEncoder.encode(ticket, "UTF-8")
        val overrideTrim = wsOverride.trim().trimEnd('/')
        if (overrideTrim.isNotEmpty()) {
            val sep = if (overrideTrim.contains("?")) "&" else "?"
            return "$overrideTrim${sep}ticket=$encodedTicket"
        }
        val uri = URI(normalizeBaseUrl(apiBaseUrl))
        val wsScheme = if (uri.scheme.equals("https", ignoreCase = true)) "wss" else "ws"
        val host = uri.host ?: "10.0.2.2"
        return if (uri.port == 8000) {
            "$wsScheme://$host:8001/?ticket=$encodedTicket"
        } else {
            val portPart = if (uri.port > 0) ":${uri.port}" else ""
            "$wsScheme://$host$portPart/prod?ticket=$encodedTicket"
        }
    }

    /** Extrae un código de emparejamiento de 8 caracteres desde texto plano o URL de QR. */
    fun extractPairCode(scanned: String): String? {
        val trimmed = scanned.trim()
        if (PAIR_CODE_REGEX.matches(trimmed)) return trimmed.uppercase(Locale.US)
        PAIR_QUERY_REGEX.find(trimmed)?.groupValues?.getOrNull(1)?.let {
            return it.uppercase(Locale.US)
        }
        return null
    }

    /** Calcula avance en UDIs contra el tope mensual digital de Cuenta Nivel 2 Bis (12,000 UDIs). */
    fun nivel2BisProgress(monthDigitalCents: Int, capDigitalUdis: Int, udiValueMxn: Double?): Nivel2BisProgress {
        val udi = if (udiValueMxn != null && udiValueMxn > 0.0) udiValueMxn else 8.45
        val monthMxn = monthDigitalCents / 100.0
        val usedUdis = monthMxn / udi
        val cap = if (capDigitalUdis > 0) capDigitalUdis else 12000
        val ratio = (usedUdis / cap.toDouble()).coerceIn(0.0, 1.0).toFloat()
        return Nivel2BisProgress(
            usedUdis = usedUdis,
            capUdis = cap,
            capMxnEstimate = cap * udi,
            ratio = ratio
        )
    }

    /** Frase clara en español mexicano para anunciar pagos confirmados por voz. */
    fun speechForPaidSale(amountCents: Int, numRef: String, keyword: String): String {
        val pesos = amountCents / 100
        val centavos = amountCents % 100
        val monto = when {
            pesos == 0 && centavos == 1 -> "un centavo"
            pesos == 0 -> "$centavos centavos"
            centavos == 0 && pesos == 1 -> "un peso"
            centavos == 0 -> "$pesos pesos"
            else -> "$pesos pesos con $centavos centavos"
        }
        val refSpoken = numRef.toCharArray().joinToString(" ")
        val prefix = if (keyword.isNotBlank()) "$keyword. " else ""
        return "${prefix}Pago confirmado por $monto. Referencia $refSpoken."
    }

    fun statusLabel(status: String): String = when (status) {
        "PENDING" -> "Esperando pago"
        "PAID" -> "Pagado"
        "PAID_LATE" -> "Pagado tarde"
        "AMOUNT_MISMATCH" -> "Monto distinto"
        "EXPIRED" -> "Vencido"
        "DELIVERED" -> "Entregado"
        "FAILED" -> "Fallido"
        "CASH_IN" -> "Entrada efectivo"
        "CASH_OUT" -> "Salida efectivo"
        else -> status
    }

    fun bankStatusLabel(status: String): String = when (status) {
        "ACTIVE" -> "Activa para CoDi"
        "PROCESSING" -> "En validación Banxico"
        "PENDING" -> "Pendiente"
        "ERROR" -> "Con error"
        else -> status
    }
}

data class Nivel2BisProgress(
    val usedUdis: Double,
    val capUdis: Int,
    val capMxnEstimate: Double,
    val ratio: Float
)
