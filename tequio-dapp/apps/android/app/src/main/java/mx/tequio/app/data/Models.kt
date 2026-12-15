package mx.tequio.app.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class HealthResponse(
    val ok: Boolean = false,
    val mode: String = "mock",
    val chainId: Int = 84532
)

@Serializable
data class LoginRequest(
    val loginHandle: String,
    val pin: String
)

@Serializable
data class AccountMembership(
    val accountId: String,
    val role: String
)

@Serializable
data class LoginResponse(
    val sessionToken: String,
    val expiresAt: Long = 0,
    val accounts: List<AccountMembership> = emptyList()
)

@Serializable
data class PairCompleteRequest(
    val pairCode: String,
    val deviceName: String = "Android"
)

@Serializable
data class PairCompleteResponse(
    val sessionToken: String,
    val accountId: String,
    val role: String
)

@Serializable
data class WsTicketResponse(
    val ticket: String,
    val expiresAt: Long = 0
)

@Serializable
data class DemoPolicy(
    val maxAmountCents: Int = 1
)

@Serializable
data class AccountProfile(
    val accountId: String,
    val displayName: String,
    val businessKeyword: String = "",
    val entityType: String = "PERSON",
    val demoPolicy: DemoPolicy? = null,
    val showPublicStats: Boolean = false
)

@Serializable
data class MeResponse(
    val userId: String,
    val accountId: String,
    val role: String,
    val account: AccountProfile
)

@Serializable
data class OnchainInfo(
    val status: String = "NONE",
    val chainId: Int = 84532,
    val saleHash: String? = null,
    val receiptTxHash: String? = null,
    val deliveryTxHash: String? = null,
    val explorerUrl: String? = null,
    val deliveryExplorerUrl: String? = null
)

@Serializable
data class Sale(
    val saleId: String,
    val merchantId: String = "",
    val channel: String = "POS",
    val status: String = "PENDING",
    val method: String = "CODI_QR",
    val amountCents: Int = 0,
    val amountMxn: Double = 0.0,
    val concept: String = "",
    val numRef: String = "",
    val codiQrId: String? = null,
    val qrString: String? = null,
    val qrImage: String? = null,
    val expiresAt: Long = 0,
    val requireOtp: Boolean = true,
    val mode: String = "mock",
    val simulated: Boolean = false,
    val createdAt: String = "",
    val peyTransactionId: String? = null,
    val trackingKey: String? = null,
    val paidAt: String? = null,
    val deliveryOtp: String? = null,
    val deliveredAt: String? = null,
    val overpaymentCount: Int = 0,
    val ticketFolio: String? = null,
    val ticketToken: String? = null,
    val ticketUrl: String? = null,
    val fiscalStatus: String? = null,
    val last4Clabe: String? = null,
    val onchain: OnchainInfo = OnchainInfo()
)

@Serializable
data class CreateSaleRequest(
    val amountCents: Int,
    val concept: String,
    val method: String = "CODI_QR",
    val phoneNumber: String? = null,
    val requireOtp: Boolean = true
)

@Serializable
data class DeliverRequest(
    val otp: String
)

@Serializable
data class SimulatePaymentRequest(
    val saleId: String,
    val duplicate: Boolean = false,
    val amountCents: Int? = null
)

@Serializable
data class CashRequest(
    val amountCents: Int,
    val note: String,
    val type: String // CASH_IN | CASH_OUT
)

@Serializable
data class CashEntry(
    val entryId: String,
    val merchantId: String = "",
    val type: String,
    val amountCents: Int,
    val note: String = "",
    val createdAt: String = "",
    val createdBy: String = ""
)

@Serializable
data class ChannelTotals(
    val codiCents: Int = 0,
    val count: Int = 0
)

@Serializable
data class CashTotals(
    val inCents: Int = 0,
    val outCents: Int = 0
)

@Serializable
data class ByChannel(
    @SerialName("POS") val pos: ChannelTotals = ChannelTotals(),
    @SerialName("WORDPRESS") val wordpress: ChannelTotals = ChannelTotals(),
    @SerialName("SHOPIFY") val shopify: ChannelTotals = ChannelTotals(),
    @SerialName("CASH") val cash: CashTotals = CashTotals()
)

@Serializable
data class Nivel2BisInfo(
    val monthDigitalCents: Int = 0,
    val capDigitalUdis: Int = 12000,
    val capTotalUdis: Int = 15000,
    val udiValueMxn: Double? = null
)

@Serializable
data class ReputationInfo(
    val merchantIdHash: String = "",
    val onchainReceipts: Int = 0,
    val onchainDeliveries: Int = 0
)

@Serializable
data class LedgerItem(
    val kind: String = "SALE",
    val id: String = "",
    val channel: String = "POS",
    val status: String = "",
    val amountCents: Int = 0,
    val label: String = "",
    val at: String = ""
)

@Serializable
data class LedgerSummary(
    val merchantId: String = "",
    val date: String = "",
    val codiTotalCents: Int = 0,
    val cashInCents: Int = 0,
    val cashOutCents: Int = 0,
    val netTotalCents: Int = 0,
    val verifiedCodiCount: Int = 0,
    val deliveredCount: Int = 0,
    val monthlyDigitalCents: Int = 0,
    val nivel2BisCapCents: Int = 0,
    val byChannel: ByChannel = ByChannel(),
    val nivel2Bis: Nivel2BisInfo = Nivel2BisInfo(),
    val reputation: ReputationInfo = ReputationInfo(),
    val simulatedCents: Int = 0,
    val recentItems: List<LedgerItem> = emptyList()
)

@Serializable
data class BankAccount(
    val bankAccountId: String,
    val alias: String = "",
    val clabeLast4: String = "",
    val codiStatus: String = "PENDING",
    val isDefault: Boolean = false
)

@Serializable
data class ChannelInfo(
    val channelId: String,
    val type: String = "WORDPRESS",
    val displayName: String = "",
    val source: String = "",
    val status: String = "ACTIVE",
    val lastEventAt: String? = null
)

@Serializable
data class ApiErrorPayload(
    val error: String = "ERROR",
    val message: String? = null
)

@Serializable
data class WsEnvelopeRaw(
    val type: String,
    val merchantId: String = "",
    val ts: Long = 0,
    val mode: String = "mock",
    val payload: JsonObject? = null
)
