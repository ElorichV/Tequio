package mx.tequio.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/**
 * Paleta exacta de tequio-dapp/packages/shared/tokens.css (contraste AA bajo el sol).
 */
object TequioColors {
    val Papel = Color(0xFFFAF7F2)
    val Superficie = Color(0xFFFFFFFF)
    val Borde = Color(0xFFE7E1D8)
    val Carbon = Color(0xFF1C1C1E)
    val Gris = Color(0xFF4B5563)
    val Nopal = Color(0xFF1F6B45)
    val NopalSuave = Color(0xFFE3F1E8)
    val Rosa = Color(0xFFC2185B)
    val Maiz = Color(0xFFF2B705)
    val AmbarTexto = Color(0xFF92400E)
    val AmbarFondo = Color(0xFFFEF3C7)
    val Error = Color(0xFFB42318)
    val ErrorFondo = Color(0xFFFDECEA)
}

private val TequioColorScheme = lightColorScheme(
    primary = TequioColors.Nopal,
    onPrimary = Color.White,
    primaryContainer = TequioColors.NopalSuave,
    onPrimaryContainer = TequioColors.Nopal,
    secondary = TequioColors.Rosa,
    onSecondary = Color.White,
    tertiary = TequioColors.AmbarTexto,
    tertiaryContainer = TequioColors.AmbarFondo,
    onTertiaryContainer = TequioColors.AmbarTexto,
    background = TequioColors.Papel,
    onBackground = TequioColors.Carbon,
    surface = TequioColors.Superficie,
    onSurface = TequioColors.Carbon,
    surfaceVariant = TequioColors.Papel,
    onSurfaceVariant = TequioColors.Gris,
    outline = TequioColors.Borde,
    error = TequioColors.Error,
    onError = Color.White,
    errorContainer = TequioColors.ErrorFondo,
    onErrorContainer = TequioColors.Error
)

private val TequioTypography = Typography(
    headlineMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 24.sp,
        lineHeight = 30.sp,
        color = TequioColors.Carbon
    ),
    titleLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 20.sp,
        lineHeight = 26.sp,
        color = TequioColors.Carbon
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 16.sp,
        lineHeight = 22.sp,
        color = TequioColors.Carbon
    ),
    bodyLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 16.sp,
        lineHeight = 22.sp,
        color = TequioColors.Carbon
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp,
        color = TequioColors.Gris
    ),
    labelLarge = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 15.sp,
        lineHeight = 20.sp
    )
)

@Composable
fun TequioTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = TequioColorScheme,
        typography = TequioTypography,
        content = content
    )
}
