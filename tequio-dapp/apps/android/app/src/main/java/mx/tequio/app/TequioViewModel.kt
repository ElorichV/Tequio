package mx.tequio.app

import android.app.Application
import android.os.Build
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import mx.tequio.app.data.BankAccount
import mx.tequio.app.data.ChannelInfo
import mx.tequio.app.data.CreateSaleRequest
import mx.tequio.app.data.LedgerSummary
import mx.tequio.app.data.MeResponse
import mx.tequio.app.data.Sale
import mx.tequio.app.data.SessionStore
import mx.tequio.app.network.ApiException
import mx.tequio.app.network.TequioApiClient
import mx.tequio.app.network.TequioWsClient
import mx.tequio.app.network.WsConnectionState
import mx.tequio.app.network.WsEvent
import mx.tequio.app.util.Formatters
import mx.tequio.app.util.SpeechSpeaker

enum class MainTab(val label: String) {
    CHARGE("Cobrar"),
    DELIVER("Entregar"),
    LEDGER("Libreta"),
    ACCOUNTS("Cuentas")
}

data class TequioUiState(
    val apiBaseUrl: String = SessionStore.DEFAULT_API_URL,
    val wsOverrideUrl: String = "",
    val ttsEnabled: Boolean = true,
    val serverMode: String = "mock",
    val isAuthenticated: Boolean = false,
    val isLoading: Boolean = false,
    val wsState: WsConnectionState = WsConnectionState.DISCONNECTED,
    val me: MeResponse? = null,
    val currentTab: MainTab = MainTab.CHARGE,
    val activeSale: Sale? = null,
    val sales: List<Sale> = emptyList(),
    val ledger: LedgerSummary? = null,
    val bankAccounts: List<BankAccount> = emptyList(),
    val channels: List<ChannelInfo> = emptyList(),
    val errorMessage: String? = null,
    val infoMessage: String? = null
)

class TequioViewModel(application: Application) : AndroidViewModel(application) {
    private val store = SessionStore(application)
    private val speaker = SpeechSpeaker(application)

    private val api = TequioApiClient(
        baseUrlProvider = { store.apiBaseUrl },
        tokenProvider = { store.sessionToken }
    )
    private val ws = TequioWsClient(
        api = api,
        apiUrlProvider = { store.apiBaseUrl },
        wsOverrideProvider = { store.wsBaseUrlOverride },
        scope = viewModelScope
    )

    private val _ui = MutableStateFlow(
        TequioUiState(
            apiBaseUrl = store.apiBaseUrl,
            wsOverrideUrl = store.wsBaseUrlOverride,
            ttsEnabled = store.ttsEnabled,
            isAuthenticated = store.sessionToken != null
        )
    )
    val ui: StateFlow<TequioUiState> = _ui.asStateFlow()

    init {
        viewModelScope.launch {
            ws.state.collect { st -> _ui.update { it.copy(wsState = st) } }
        }
        viewModelScope.launch {
            ws.events.collect { ev -> handleWsEvent(ev) }
        }
        checkHealth()
        if (store.sessionToken != null) {
            bootstrapSession()
        }
    }

    fun selectTab(tab: MainTab) {
        _ui.update { it.copy(currentTab = tab, errorMessage = null) }
        when (tab) {
            MainTab.DELIVER -> refreshSales()
            MainTab.LEDGER -> refreshLedger()
            MainTab.ACCOUNTS -> refreshAccountsAndChannels()
            MainTab.CHARGE -> Unit
        }
    }

    fun clearMessages() {
        _ui.update { it.copy(errorMessage = null, infoMessage = null) }
    }

    fun toggleTts() {
        val next = !_ui.value.ttsEnabled
        store.ttsEnabled = next
        _ui.update {
            it.copy(
                ttsEnabled = next,
                infoMessage = if (next) "Voz de confirmación activada." else "Voz silenciada."
            )
        }
    }

    fun updateServerConfig(apiUrl: String, wsOverride: String) {
        val cleanApi = Formatters.normalizeBaseUrl(apiUrl)
        val cleanWs = wsOverride.trim().trimEnd('/')
        store.apiBaseUrl = cleanApi
        store.wsBaseUrlOverride = cleanWs
        _ui.update {
            it.copy(
                apiBaseUrl = cleanApi,
                wsOverrideUrl = cleanWs,
                infoMessage = "Servidor guardado: $cleanApi",
                errorMessage = null
            )
        }
        checkHealth()
        if (_ui.value.isAuthenticated) {
            ws.stop()
            ws.start()
            refreshAll()
        }
    }

    fun checkHealth() {
        viewModelScope.launch {
            runCatching { api.health() }
                .onSuccess { h -> _ui.update { it.copy(serverMode = h.mode) } }
        }
    }

    fun login(handle: String, pin: String) {
        if (handle.isBlank() || pin.length < 4) {
            _ui.update { it.copy(errorMessage = "Escribe tu usuario y PIN.") }
            return
        }
        viewModelScope.launch {
            _ui.update { it.copy(isLoading = true, errorMessage = null) }
            try {
                val res = api.login(handle, pin)
                store.sessionToken = res.sessionToken
                _ui.update { it.copy(isAuthenticated = true, isLoading = false) }
                bootstrapSession()
            } catch (e: ApiException) {
                _ui.update { it.copy(isLoading = false, errorMessage = e.message) }
            }
        }
    }

    fun pairWithCode(rawCode: String) {
        val code = Formatters.extractPairCode(rawCode) ?: rawCode.trim().uppercase()
        if (code.length != 8) {
            _ui.update { it.copy(errorMessage = "El código de vinculación debe tener 8 caracteres.") }
            return
        }
        viewModelScope.launch {
            _ui.update { it.copy(isLoading = true, errorMessage = null) }
            try {
                val device = "${Build.MANUFACTURER} ${Build.MODEL}".take(40)
                val res = api.pairComplete(code, device)
                store.sessionToken = res.sessionToken
                _ui.update { it.copy(isAuthenticated = true, isLoading = false, infoMessage = "Dispositivo vinculado.") }
                bootstrapSession()
            } catch (e: ApiException) {
                _ui.update { it.copy(isLoading = false, errorMessage = e.message) }
            }
        }
    }

    fun logout() {
        viewModelScope.launch {
            ws.stop()
            api.logout()
            store.clearSession()
            _ui.update {
                TequioUiState(
                    apiBaseUrl = store.apiBaseUrl,
                    wsOverrideUrl = store.wsBaseUrlOverride,
                    ttsEnabled = store.ttsEnabled,
                    serverMode = it.serverMode,
                    isAuthenticated = false
                )
            }
        }
    }

    private fun bootstrapSession() {
        viewModelScope.launch {
            _ui.update { it.copy(isLoading = true, errorMessage = null) }
            try {
                val me = api.me()
                _ui.update { it.copy(me = me, isAuthenticated = true, isLoading = false) }
                checkHealth()
                ws.start()
                refreshAll()
            } catch (e: ApiException) {
                if (e.statusCode == 401) {
                    store.clearSession()
                    _ui.update { it.copy(isAuthenticated = false, isLoading = false, errorMessage = e.message) }
                } else {
                    _ui.update { it.copy(isLoading = false, errorMessage = e.message) }
                }
            }
        }
    }

    fun refreshAll() {
        refreshSales()
        refreshLedger()
        refreshAccountsAndChannels()
    }

    fun createSale(amountText: String, concept: String, method: String, phoneNumber: String) {
        val cents = Formatters.parseMxnToCents(amountText)
        if (cents == null) {
            _ui.update { it.copy(errorMessage = "Ingresa un monto válido en MXN (ej. 0.01 o 25.00).") }
            return
        }
        val cleanPhone = phoneNumber.filter { it.isDigit() }
        if (method == "CODI_PN" && cleanPhone.length != 10) {
            _ui.update { it.copy(errorMessage = "Para notificación push CoDi escribe un celular de 10 dígitos.") }
            return
        }
        viewModelScope.launch {
            _ui.update { it.copy(isLoading = true, errorMessage = null, infoMessage = null) }
            try {
                val sale = api.createSale(
                    CreateSaleRequest(
                        amountCents = cents,
                        concept = concept.trim().ifBlank { "Venta mostrador" }.take(40),
                        method = method,
                        phoneNumber = if (method == "CODI_PN") cleanPhone else null,
                        requireOtp = true
                    )
                )
                _ui.update { state ->
                    state.copy(
                        isLoading = false,
                        activeSale = sale,
                        sales = listOf(sale) + state.sales.filterNot { it.saleId == sale.saleId }
                    )
                }
            } catch (e: ApiException) {
                _ui.update { it.copy(isLoading = false, errorMessage = e.message) }
            }
        }
    }

    fun clearActiveSale() {
        _ui.update { it.copy(activeSale = null, errorMessage = null) }
    }

    fun refreshActiveSale() {
        val saleId = _ui.value.activeSale?.saleId ?: return
        viewModelScope.launch {
            runCatching { api.getSale(saleId) }.onSuccess { updated ->
                upsertSale(updated)
            }
        }
    }

    fun simulateActivePayment() {
        val sale = _ui.value.activeSale ?: return
        if (sale.mode != "mock") {
            _ui.update { it.copy(errorMessage = "La simulación solo está habilitada en modo mock.") }
            return
        }
        viewModelScope.launch {
            _ui.update { it.copy(isLoading = true, errorMessage = null) }
            try {
                api.simulatePayment(sale.saleId)
                val updated = api.getSale(sale.saleId)
                upsertSale(updated)
                refreshLedger()
                _ui.update { it.copy(isLoading = false, infoMessage = "Pago simulado recibido (SIMULADO).") }
            } catch (e: ApiException) {
                _ui.update { it.copy(isLoading = false, errorMessage = e.message) }
            }
        }
    }

    fun deliverSale(saleId: String, otp: String) {
        val cleanOtp = otp.filter { it.isDigit() }
        if (cleanOtp.length != 6) {
            _ui.update { it.copy(errorMessage = "El PIN OTP de entrega tiene 6 dígitos.") }
            return
        }
        viewModelScope.launch {
            _ui.update { it.copy(isLoading = true, errorMessage = null, infoMessage = null) }
            try {
                val delivered = api.deliverSale(saleId, cleanOtp)
                upsertSale(delivered)
                refreshLedger()
                _ui.update { it.copy(isLoading = false, infoMessage = "Entrega confirmada para ref. ${delivered.numRef}.") }
            } catch (e: ApiException) {
                _ui.update { it.copy(isLoading = false, errorMessage = e.message) }
            }
        }
    }

    fun addCash(type: String, amountText: String, note: String) {
        val cents = Formatters.parseMxnToCents(amountText)
        if (cents == null) {
            _ui.update { it.copy(errorMessage = "Monto inválido para efectivo.") }
            return
        }
        viewModelScope.launch {
            _ui.update { it.copy(isLoading = true, errorMessage = null, infoMessage = null) }
            try {
                api.addCash(type, cents, note.ifBlank { if (type == "CASH_IN") "Venta efectivo" else "Gasto caja" })
                refreshLedger()
                _ui.update {
                    it.copy(
                        isLoading = false,
                        infoMessage = if (type == "CASH_IN") "Entrada de efectivo anotada." else "Salida de efectivo anotada."
                    )
                }
            } catch (e: ApiException) {
                _ui.update { it.copy(isLoading = false, errorMessage = e.message) }
            }
        }
    }

    fun refreshSales() {
        viewModelScope.launch {
            runCatching { api.listSales() }.onSuccess { list ->
                _ui.update { state ->
                    val refreshedActive = state.activeSale?.let { cur -> list.find { it.saleId == cur.saleId } ?: cur }
                    state.copy(sales = list, activeSale = refreshedActive)
                }
            }
        }
    }

    fun refreshLedger() {
        viewModelScope.launch {
            runCatching { api.ledgerSummary() }.onSuccess { summary ->
                _ui.update { it.copy(ledger = summary) }
            }
        }
    }

    fun refreshAccountsAndChannels() {
        viewModelScope.launch {
            runCatching { api.listBankAccounts() }.onSuccess { accounts ->
                _ui.update { it.copy(bankAccounts = accounts) }
            }
            runCatching { api.listChannels() }.onSuccess { channels ->
                _ui.update { it.copy(channels = channels) }
            }
        }
    }

    private fun handleWsEvent(event: WsEvent) {
        when (event) {
            is WsEvent.SaleUpdated -> {
                upsertSale(event.sale)
                if (event.type == "sale.paid" || event.type == "channel.sale.paid") {
                    if (_ui.value.ttsEnabled) {
                        val kw = _ui.value.me?.account?.businessKeyword.orEmpty()
                        speaker.speak(Formatters.speechForPaidSale(event.sale.amountCents, event.sale.numRef, kw))
                    }
                    refreshLedger()
                }
            }
            WsEvent.LedgerUpdated -> refreshLedger()
            is WsEvent.OverpaymentAlert -> {
                _ui.update {
                    it.copy(
                        infoMessage = "Alerta: llegó un segundo pago por ${Formatters.formatMxn(event.amountCents)}."
                    )
                }
            }
            WsEvent.SessionRevoked -> {
                store.clearSession()
                _ui.update { it.copy(isAuthenticated = false, errorMessage = "Tu sesión fue cerrada.") }
            }
        }
    }

    private fun upsertSale(sale: Sale) {
        _ui.update { state ->
            val updatedActive = if (state.activeSale?.saleId == sale.saleId) sale else state.activeSale
            val updatedList = listOf(sale) + state.sales.filterNot { it.saleId == sale.saleId }
            state.copy(activeSale = updatedActive, sales = updatedList)
        }
    }

    override fun onCleared() {
        ws.stop()
        speaker.shutdown()
        super.onCleared()
    }
}
