package mx.tequio.app.data

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

/**
 * Guarda el token de sesión en EncryptedSharedPreferences (AES-256 GCM).
 * Nunca registra tokens ni PINs en logs.
 */
class SessionStore(context: Context) {
    private val prefs: SharedPreferences = try {
        val masterKey = MasterKey.Builder(context)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()
        EncryptedSharedPreferences.create(
            context,
            PREFS_FILE,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
        )
    } catch (_: Exception) {
        // Respaldo solo si el keystore del dispositivo está corrupto tras restauración.
        context.getSharedPreferences(PREFS_FILE + "_fallback", Context.MODE_PRIVATE)
    }

    var sessionToken: String?
        get() = prefs.getString(KEY_TOKEN, null)?.takeIf { it.isNotBlank() }
        set(value) {
            prefs.edit().apply {
                if (value.isNullOrBlank()) remove(KEY_TOKEN) else putString(KEY_TOKEN, value)
            }.apply()
        }

    var apiBaseUrl: String
        get() = prefs.getString(KEY_API_URL, DEFAULT_API_URL) ?: DEFAULT_API_URL
        set(value) {
            prefs.edit().putString(KEY_API_URL, value.trim().trimEnd('/')).apply()
        }

    var wsBaseUrlOverride: String
        get() = prefs.getString(KEY_WS_URL, "") ?: ""
        set(value) {
            prefs.edit().putString(KEY_WS_URL, value.trim().trimEnd('/')).apply()
        }

    var ttsEnabled: Boolean
        get() = prefs.getBoolean(KEY_TTS_ENABLED, true)
        set(value) {
            prefs.edit().putBoolean(KEY_TTS_ENABLED, value).apply()
        }

    fun clearSession() {
        prefs.edit().remove(KEY_TOKEN).apply()
    }

    companion object {
        const val DEFAULT_API_URL = "http://10.0.2.2:8000"
        private const val PREFS_FILE = "tequio_secure_session"
        private const val KEY_TOKEN = "session_token"
        private const val KEY_API_URL = "api_base_url"
        private const val KEY_WS_URL = "ws_base_url"
        private const val KEY_TTS_ENABLED = "tts_enabled"
    }
}
