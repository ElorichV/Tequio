package mx.tequio.app.util

import android.content.Context
import android.speech.tts.TextToSpeech
import java.util.Locale

/**
 * Síntesis de voz nativa de Android en español de México (es-MX) para La Chicharra.
 * Sin descargas ni dependencias externas; si el dispositivo no tiene motor TTS, falla en silencio.
 */
class SpeechSpeaker(context: Context) {
    private var tts: TextToSpeech? = null
    @Volatile
    private var ready = false

    init {
        tts = TextToSpeech(context.applicationContext) { status ->
            if (status == TextToSpeech.SUCCESS) {
                val res = tts?.setLanguage(Locale("es", "MX"))
                ready = res != TextToSpeech.LANG_MISSING_DATA && res != TextToSpeech.LANG_NOT_SUPPORTED
                if (!ready) {
                    val fallback = tts?.setLanguage(Locale("es"))
                    ready = fallback != TextToSpeech.LANG_MISSING_DATA && fallback != TextToSpeech.LANG_NOT_SUPPORTED
                }
            }
        }
    }

    fun speak(text: String) {
        if (!ready || text.isBlank()) return
        tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "tequio_${System.currentTimeMillis()}")
    }

    fun shutdown() {
        ready = false
        tts?.stop()
        tts?.shutdown()
        tts = null
    }
}
