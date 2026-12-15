package mx.tequio.app

import mx.tequio.app.util.Formatters
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class FormattersTest {

    @Test
    fun parseMxnToCents_handlesValidAndInvalidInputs() {
        assertEquals(1, Formatters.parseMxnToCents("0.01"))
        assertEquals(1000, Formatters.parseMxnToCents("10"))
        assertEquals(2550, Formatters.parseMxnToCents("$25.50"))
        assertEquals(120000, Formatters.parseMxnToCents("1,200.00"))
        assertNull(Formatters.parseMxnToCents("0"))
        assertNull(Formatters.parseMxnToCents("-5.00"))
        assertNull(Formatters.parseMxnToCents(""))
        assertNull(Formatters.parseMxnToCents("abc"))
    }

    @Test
    fun buildWsUrl_derivesLocalAndProductionEndpoints() {
        assertEquals(
            "ws://10.0.2.2:8001/?ticket=tkt_1",
            Formatters.buildWsUrl("http://10.0.2.2:8000", "", "tkt_1")
        )
        assertEquals(
            "ws://192.168.1.50:8001/?ticket=tkt_2",
            Formatters.buildWsUrl("http://192.168.1.50:8000/", "", "tkt_2")
        )
        assertEquals(
            "wss://tequio.example.mx/prod?ticket=tkt_3",
            Formatters.buildWsUrl("https://tequio.example.mx", "", "tkt_3")
        )
        assertEquals(
            "wss://ws.custom.mx/prod?ticket=tkt_4",
            Formatters.buildWsUrl("https://tequio.example.mx", "wss://ws.custom.mx/prod", "tkt_4")
        )
    }

    @Test
    fun extractPairCode_acceptsRawCodeAndUrl() {
        assertEquals("ABCD1234", Formatters.extractPairCode("abcd1234"))
        assertEquals("ZX90QW12", Formatters.extractPairCode("https://tequio.mx/mobile?pairCode=zx90qw12"))
        assertEquals("12345678", Formatters.extractPairCode("tequio://pair?code=12345678"))
        assertNull(Formatters.extractPairCode("SHORT"))
        assertNull(Formatters.extractPairCode("https://example.com/no-code"))
    }

    @Test
    fun nivel2BisProgress_calculatesUdisRatio() {
        val p = Formatters.nivel2BisProgress(
            monthDigitalCents = 5070000, // $50,700 MXN -> 6,000 UDIs at 8.45
            capDigitalUdis = 12000,
            udiValueMxn = 8.45
        )
        assertEquals(6000.0, p.usedUdis, 0.5)
        assertEquals(0.5f, p.ratio, 0.01f)
    }

    @Test
    fun speechForPaidSale_formatsMexicanSpanishClearly() {
        val s = Formatters.speechForPaidSale(1, "4821", "nopal")
        assertTrue(s.contains("nopal"))
        assertTrue(s.contains("un centavo"))
        assertTrue(s.contains("4 8 2 1"))
    }
}
