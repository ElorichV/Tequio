package mx.tequio.app

import kotlinx.coroutines.test.runTest
import mx.tequio.app.data.CreateSaleRequest
import mx.tequio.app.network.ApiException
import mx.tequio.app.network.TequioApiClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test

class TequioApiClientTest {
    private lateinit var server: MockWebServer
    private var token: String? = "tok_test_123"
    private lateinit var client: TequioApiClient

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        client = TequioApiClient(
            baseUrlProvider = { server.url("/").toString().trimEnd('/') },
            tokenProvider = { token }
        )
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun loginAndPairComplete_parseTokens() = runTest {
        server.enqueue(
            MockResponse().setBody(
                """{"sessionToken":"tok_login","expiresAt":9999999,"accounts":[{"accountId":"puesto-rosa-01","role":"OWNER"}]}"""
            )
        )
        val loginRes = client.login("rosa", "123456")
        assertEquals("tok_login", loginRes.sessionToken)
        assertEquals("/api/auth/login", server.takeRequest().path)

        server.enqueue(
            MockResponse().setBody(
                """{"sessionToken":"tok_pair","accountId":"puesto-rosa-01","role":"CASHIER"}"""
            )
        )
        val pairRes = client.pairComplete("ABCD1234", "Pixel")
        assertEquals("tok_pair", pairRes.sessionToken)
        assertEquals("CASHIER", pairRes.role)
        assertEquals("/api/auth/pair/complete", server.takeRequest().path)
    }

    @Test
    fun createAndDeliverSale_followFrozenContract() = runTest {
        server.enqueue(
            MockResponse().setResponseCode(201).setBody(
                """{
                  "saleId":"sale_01","merchantId":"puesto-rosa-01","channel":"POS","status":"PENDING",
                  "method":"CODI_QR","amountCents":1,"amountMxn":0.01,"concept":"Tamal","numRef":"482190",
                  "codiQrId":"mockqr_1","qrString":"SIMULADO|mockqr_1|0.01|482190","qrImage":null,
                  "expiresAt":1800000000,"requireOtp":true,"mode":"mock","simulated":false,
                  "createdAt":"2026-12-05T12:00:00Z","peyTransactionId":null,"trackingKey":null,
                  "paidAt":null,"deliveryOtp":null,"deliveredAt":null,"overpaymentCount":0,
                  "onchain":{"status":"NONE","chainId":84532,"saleHash":null,"receiptTxHash":null,
                  "deliveryTxHash":null,"explorerUrl":null,"deliveryExplorerUrl":null}
                }"""
            )
        )
        val sale = client.createSale(CreateSaleRequest(amountCents = 1, concept = "Tamal", method = "CODI_QR"))
        assertEquals("sale_01", sale.saleId)
        assertEquals("482190", sale.numRef)
        val req = server.takeRequest()
        assertEquals("Bearer tok_test_123", req.getHeader("Authorization"))
        assertEquals("/api/sales", req.path)

        server.enqueue(
            MockResponse().setBody(
                """{
                  "saleId":"sale_01","status":"DELIVERED","amountCents":1,"concept":"Tamal","numRef":"482190",
                  "onchain":{"status":"ANCHORED","chainId":84532,"explorerUrl":"https://sepolia.basescan.org/tx/0xabc"}
                }"""
            )
        )
        val delivered = client.deliverSale("sale_01", "123456")
        assertEquals("DELIVERED", delivered.status)
        assertEquals("https://sepolia.basescan.org/tx/0xabc", delivered.onchain.explorerUrl)
        assertEquals("/api/sales/sale_01/deliver", server.takeRequest().path)
    }

    @Test
    fun ledgerSummaryAndAccounts_parseOmnichannelAndLast4() = runTest {
        server.enqueue(
            MockResponse().setBody(
                """{
                  "merchantId":"puesto-rosa-01","date":"2026-12-05","codiTotalCents":501,"cashInCents":1000,
                  "cashOutCents":200,"netTotalCents":1301,"verifiedCodiCount":2,"deliveredCount":1,
                  "monthlyDigitalCents":501,"nivel2BisCapCents":10000000,
                  "byChannel":{
                    "POS":{"codiCents":1,"count":1},
                    "WORDPRESS":{"codiCents":500,"count":1},
                    "SHOPIFY":{"codiCents":0,"count":0},
                    "CASH":{"inCents":1000,"outCents":200}
                  },
                  "nivel2Bis":{"monthDigitalCents":501,"capDigitalUdis":12000,"capTotalUdis":15000,"udiValueMxn":8.45},
                  "reputation":{"merchantIdHash":"0x123","onchainReceipts":2,"onchainDeliveries":1},
                  "recentItems":[]
                }"""
            )
        )
        val summary = client.ledgerSummary()
        assertEquals(1301, summary.netTotalCents)
        assertEquals(500, summary.byChannel.wordpress.codiCents)
        assertEquals(12000, summary.nivel2Bis.capDigitalUdis)

        server.enqueue(
            MockResponse().setBody(
                """[{"bankAccountId":"ba_1","alias":"BBVA Rosa","clabeLast4":"5713","codiStatus":"ACTIVE","isDefault":true}]"""
            )
        )
        val accounts = client.listBankAccounts()
        assertEquals(1, accounts.size)
        assertEquals("5713", accounts[0].clabeLast4)
        assertEquals("ACTIVE", accounts[0].codiStatus)
    }

    @Test
    fun apiError_mapsKnownCodesToSpanishMessages() = runTest {
        server.enqueue(MockResponse().setResponseCode(422).setBody("""{"error":"DEMO_LIMIT_EXCEEDED"}"""))
        try {
            client.createSale(CreateSaleRequest(amountCents = 500, concept = "Prueba"))
            fail("Expected ApiException")
        } catch (e: ApiException) {
            assertEquals(422, e.statusCode)
            assertEquals("DEMO_LIMIT_EXCEEDED", e.errorCode)
            assertTrue(e.message.contains("0.01"))
        }
    }
}
