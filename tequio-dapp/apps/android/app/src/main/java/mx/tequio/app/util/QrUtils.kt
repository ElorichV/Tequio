package mx.tequio.app.util

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.util.Base64
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.MultiFormatReader
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeWriter

object QrUtils {
    /** Decodifica un data URL PNG ("data:image/png;base64,...") o base64 puro en Bitmap. */
    fun decodeBase64Image(qrImage: String?): Bitmap? {
        if (qrImage.isNullOrBlank()) return null
        return try {
            val clean = qrImage.substringAfter("base64,", qrImage)
            val bytes = Base64.decode(clean, Base64.DEFAULT)
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
        } catch (_: Exception) {
            null
        }
    }

    /** Genera un Bitmap QR nítido en memoria con ZXing (útil cuando qrImage es null en modo mock). */
    fun generateQrBitmap(content: String, sizePx: Int = 512): Bitmap? {
        if (content.isBlank()) return null
        return try {
            val matrix = QRCodeWriter().encode(content, BarcodeFormat.QR_CODE, sizePx, sizePx)
            val pixels = IntArray(sizePx * sizePx)
            for (y in 0 until sizePx) {
                val offset = y * sizePx
                for (x in 0 until sizePx) {
                    pixels[offset + x] = if (matrix[x, y]) Color.BLACK else Color.WHITE
                }
            }
            Bitmap.createBitmap(pixels, sizePx, sizePx, Bitmap.Config.RGB_565)
        } catch (_: Exception) {
            null
        }
    }

    /** Decodifica un código QR desde el plano Y (luma) de un frame YUV_420_888 de CameraX. */
    fun decodeQrFromLuma(yBytes: ByteArray, width: Int, height: Int): String? {
        if (width <= 0 || height <= 0 || yBytes.size < width * height) return null
        return try {
            val source = PlanarYUVLuminanceSource(
                yBytes, width, height,
                0, 0, width, height,
                false
            )
            val bitmap = BinaryBitmap(HybridBinarizer(source))
            val reader = MultiFormatReader().apply {
                setHints(mapOf(DecodeHintType.POSSIBLE_FORMATS to listOf(BarcodeFormat.QR_CODE)))
            }
            reader.decodeWithState(bitmap).text
        } catch (_: Exception) {
            null
        }
    }
}
