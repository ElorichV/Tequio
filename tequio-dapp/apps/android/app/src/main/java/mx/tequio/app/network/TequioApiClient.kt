package mx.tequio.app.network

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import mx.tequio.app.data.ApiErrorPayload
import mx.tequio.app.data.BankAccount
import mx.tequio.app.data.CashEntry
import mx.tequio.app.data.CashRequest
import mx.tequio.app.data.ChannelInfo
import mx.tequio.app.data.CreateSaleRequest
import mx.tequio.app.data.DeliverRequest
import mx.tequio.app.data.HealthResponse
import mx.tequio.app.data.LedgerSummary
import mx.tequio.app.data.LoginRequest
import mx.tequio.app.data.LoginResponse
import mx.tequio.app.data.MeResponse
import mx.tequio.app.data.PairCompleteRequest
import mx.tequio.app.data.PairCompleteResponse
import mx.tequio.app.data.Sale
import mx.tequio.app.data.SimulatePaymentRequest
import mx.tequio.app.data.WsTicketResponse
import mx.tequio.app.util.Formatters
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.util.concurrent.TimeUnit

class ApiException(
    val statusCode: Int,
    val errorCode: String,
    override val message: String
) : Exception(message)

/**
 * Cliente HTTP ligero sobre OkHttp con timeouts pensados para redes 3G/4G lentas.
 * Conectado a las rutas congeladas de tequio-dapp/backend/routes.json.
 */
class TequioApiClient(
    private val baseUrlProvider: () -> String,
    private val tokenProvider: () -> String?,
    val httpClient: OkHttpClient = defaultOkHttp()
) {
    val json = Json {
        ignoreUnknownKeys = true
        isLenient = true
        coerceInputValues = true
        encodeDefaults = true
    }

    suspend fun health(): HealthResponse = get("/api/health", auth = false)

    suspend fun login(loginHandle: String, pin: String): LoginResponse =
        post("/api/auth/login", LoginRequest(loginHandle.trim(), pin.trim()), auth = false)

    suspend fun pairComplete(pairCode: String, deviceName: String = "Android"): PairCompleteResponse =
        post("/api/auth/pair/complete", PairCompleteRequest(pairCode.trim().uppercase(), deviceName), auth = false)

    suspend fun logout() {
        runCatching { postUnit("/api/auth/logout", auth = true) }
    }

    suspend fun me(): MeResponse = get("/api/me", auth = true)

    suspend fun wsTicket(): WsTicketResponse = postEmpty("/api/auth/ws-ticket", auth = true)

    suspend fun createSale(request: CreateSaleRequest): Sale = post("/api/sales", request, auth = true)

    suspend fun listSales(date: String? = null): List<Sale> {
        val query = if (!date.isNullOrBlank()) "?date=$date" else ""
        return get("/api/sales$query", auth = true)
    }

    suspend fun getSale(saleId: String): Sale = get("/api/sales/$saleId", auth = true)

    suspend fun deliverSale(saleId: String, otp: String): Sale =
        post("/api/sales/$saleId/deliver", DeliverRequest(otp.trim()), auth = true)

    suspend fun simulatePayment(saleId: String, duplicate: Boolean = false, amountCents: Int? = null): Unit {
        postUnit("/api/demo/simulate-payment", SimulatePaymentRequest(saleId, duplicate, amountCents), auth = true)
    }

    suspend fun addCash(type: String, amountCents: Int, note: String): CashEntry =
        post("/api/ledger/cash", CashRequest(amountCents = amountCents, note = note.trim(), type = type), auth = true)

    suspend fun ledgerSummary(date: String? = null): LedgerSummary {
        val query = if (!date.isNullOrBlank()) "?date=$date" else ""
        return get("/api/ledger/summary$query", auth = true)
    }

    suspend fun listBankAccounts(): List<BankAccount> = get("/api/bank-accounts", auth = true)

    suspend fun listChannels(): List<ChannelInfo> = get("/api/channels", auth = true)

    private suspend inline fun <reified T> get(path: String, auth: Boolean): T =
        execute(method = "GET", path = path, bodyJson = null, auth = auth) { body ->
            json.decodeFromString<T>(body)
        }

    private suspend inline fun <reified Req, reified Res> post(path: String, payload: Req, auth: Boolean): Res {
        val bodyStr = json.encodeToString(payload)
        return execute(method = "POST", path = path, bodyJson = bodyStr, auth = auth) { body ->
            json.decodeFromString<Res>(body)
        }
    }

    private suspend inline fun <reified Res> postEmpty(path: String, auth: Boolean): Res =
        execute(method = "POST", path = path, bodyJson = "{}", auth = auth) { body ->
            json.decodeFromString<Res>(body)
        }

    private suspend inline fun <reified Req> postUnit(path: String, payload: Req, auth: Boolean) {
        val bodyStr = json.encodeToString(payload)
        execute(method = "POST", path = path, bodyJson = bodyStr, auth = auth) { Unit }
    }

    private suspend fun postUnit(path: String, auth: Boolean) {
        execute(method = "POST", path = path, bodyJson = "{}", auth = auth) { Unit }
    }

    private suspend fun <T> execute(
        method: String,
        path: String,
        bodyJson: String?,
        auth: Boolean,
        parser: (String) -> T
    ): T = withContext(Dispatchers.IO) {
        val baseUrl = Formatters.normalizeBaseUrl(baseUrlProvider())
        val builder = Request.Builder()
            .url(baseUrl + path)
            .header("Accept", "application/json")
        if (auth) {
            val token = tokenProvider()
            if (token.isNullOrBlank()) {
                throw ApiException(401, "NO_SESSION", "Inicia sesión para continuar.")
            }
            builder.header("Authorization", "Bearer $token")
        }
        if (method == "POST") {
            val body = (bodyJson ?: "{}").toRequestBody(JSON_MEDIA_TYPE)
            builder.post(body)
        } else {
            builder.get()
        }

        val response = try {
            httpClient.newCall(builder.build()).execute()
        } catch (e: IOException) {
            throw ApiException(0, "NETWORK_ERROR", "Sin conexión con el servidor. Revisa tu red o URL.")
        }

        response.use { res ->
            val raw = res.body?.string().orEmpty()
            if (!res.isSuccessful) {
                val parsed = runCatching { json.decodeFromString<ApiErrorPayload>(raw) }.getOrNull()
                val code = parsed?.error ?: "HTTP_${res.code}"
                val msg = humanError(res.code, code, parsed?.message)
                throw ApiException(res.code, code, msg)
            }
            parser(raw)
        }
    }

    private fun humanError(status: Int, code: String, detail: String?): String = when (code) {
        "INVALID_CREDENTIALS" -> "Usuario o PIN incorrecto."
        "ACCOUNT_LOCKED" -> "Demasiados intentos fallidos. Espera 15 minutos."
        "INVALID_PAIR_CODE", "PAIR_CODE_EXPIRED" -> "Código de vinculación inválido o vencido."
        "DEMO_LIMIT_EXCEEDED" -> "En modo demo live el monto máximo es $0.01 MXN."
        "INVALID_OTP" -> "Código OTP incorrecto. Verifica los 6 dígitos."
        "OTP_LOCKED" -> "Se agotaron los intentos de OTP para esta venta."
        "UNAUTHORIZED", "SESSION_EXPIRED" -> "Tu sesión venció. Vuelve a iniciar sesión."
        "FORBIDDEN" -> "Tu rol no tiene permiso para esta acción."
        else -> detail?.takeIf { it.isNotBlank() } ?: "Error $status ($code)"
    }

    companion object {
        private val JSON_MEDIA_TYPE = "application/json; charset=utf-8".toMediaType()

        fun defaultOkHttp(): OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(20, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(20, TimeUnit.SECONDS)
            .pingInterval(25, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .build()
    }
}
