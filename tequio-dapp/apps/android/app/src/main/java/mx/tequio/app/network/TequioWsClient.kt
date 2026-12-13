package mx.tequio.app.network

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.serialization.json.decodeFromJsonElement
import mx.tequio.app.data.Sale
import mx.tequio.app.data.WsEnvelopeRaw
import mx.tequio.app.util.Formatters
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener

enum class WsConnectionState { DISCONNECTED, CONNECTING, CONNECTED }

sealed class WsEvent {
    data class SaleUpdated(val type: String, val sale: Sale) : WsEvent()
    data object LedgerUpdated : WsEvent()
    data class OverpaymentAlert(val saleId: String, val amountCents: Int) : WsEvent()
    data object SessionRevoked : WsEvent()
}

/**
 * Cliente WebSocket con reconexión automática para redes móviles intermitentes.
 * Cada reconexión pide un ticket nuevo de un solo uso (POST /api/auth/ws-ticket).
 */
class TequioWsClient(
    private val api: TequioApiClient,
    private val apiUrlProvider: () -> String,
    private val wsOverrideProvider: () -> String,
    private val scope: CoroutineScope
) {
    private val _state = MutableStateFlow(WsConnectionState.DISCONNECTED)
    val state: StateFlow<WsConnectionState> = _state.asStateFlow()

    private val _events = MutableSharedFlow<WsEvent>(extraBufferCapacity = 32)
    val events: SharedFlow<WsEvent> = _events.asSharedFlow()

    private var activeSocket: WebSocket? = null
    private var connectJob: Job? = null
    private var running = false
    private var backoffMs = 2_000L

    fun start() {
        if (running) return
        running = true
        backoffMs = 2_000L
        scheduleConnect(0L)
    }

    fun stop() {
        running = false
        connectJob?.cancel()
        connectJob = null
        activeSocket?.close(1000, "logout")
        activeSocket = null
        _state.value = WsConnectionState.DISCONNECTED
    }

    private fun scheduleConnect(delayMs: Long) {
        if (!running) return
        connectJob?.cancel()
        connectJob = scope.launch {
            if (delayMs > 0) delay(delayMs)
            if (!running || !isActive) return@launch
            _state.value = WsConnectionState.CONNECTING
            val ticket = try {
                api.wsTicket().ticket
            } catch (e: ApiException) {
                if (e.statusCode == 401) {
                    _events.tryEmit(WsEvent.SessionRevoked)
                    stop()
                    return@launch
                }
                _state.value = WsConnectionState.DISCONNECTED
                retryLater()
                return@launch
            } catch (_: Exception) {
                _state.value = WsConnectionState.DISCONNECTED
                retryLater()
                return@launch
            }

            val wsUrl = Formatters.buildWsUrl(apiUrlProvider(), wsOverrideProvider(), ticket)
            val request = Request.Builder().url(wsUrl).build()
            activeSocket?.cancel()
            activeSocket = api.httpClient.newWebSocket(request, object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    backoffMs = 2_000L
                    _state.value = WsConnectionState.CONNECTED
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    parseAndEmit(text)
                }

                override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                    _state.value = WsConnectionState.DISCONNECTED
                    if (running) retryLater()
                }

                override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                    _state.value = WsConnectionState.DISCONNECTED
                    if (running) retryLater()
                }
            })
        }
    }

    private fun retryLater() {
        val next = backoffMs
        backoffMs = (backoffMs * 2).coerceAtMost(30_000L)
        scheduleConnect(next)
    }

    private fun parseAndEmit(raw: String) {
        val envelope = runCatching { api.json.decodeFromString<WsEnvelopeRaw>(raw) }.getOrNull() ?: return
        val payload = envelope.payload
        when (envelope.type) {
            "sale.created", "sale.paid", "sale.expired", "receipt.anchored",
            "sale.delivered", "delivery.anchored", "channel.sale.paid" -> {
                if (payload != null) {
                    runCatching { api.json.decodeFromJsonElement<Sale>(payload) }.getOrNull()?.let { sale ->
                        _events.tryEmit(WsEvent.SaleUpdated(envelope.type, sale))
                    }
                }
            }
            "ledger.updated" -> _events.tryEmit(WsEvent.LedgerUpdated)
            "sale.overpayment", "channel.sale.overpayment" -> {
                val saleId = payload?.get("saleId")?.toString()?.trim('"').orEmpty()
                val amount = payload?.get("amountCents")?.toString()?.toIntOrNull() ?: 0
                _events.tryEmit(WsEvent.OverpaymentAlert(saleId, amount))
            }
            "session.revoked" -> {
                _events.tryEmit(WsEvent.SessionRevoked)
                stop()
            }
        }
    }
}
