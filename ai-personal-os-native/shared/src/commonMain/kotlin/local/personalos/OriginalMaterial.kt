package local.personalos

import com.haooz.softglass.GlassMaterialLevel
import com.haooz.softglass.GlassPreset
import com.haooz.softglass.chromeStyle

/** Original renderer; keep blurred coverage complete and reduce only its fog tint. */
object OriginalMaterial {
    const val DefaultBlurDp = 12f
    val spec = GlassPreset.Default
    val level = GlassMaterialLevel.FROSTED
    fun style(isDark: Boolean) = spec.chromeStyle(level, isDark).copy(
        innerColorWhite = 0.04f,
        innerColorMix = 0.16f,
        brightness = 0.02f,
        luminanceAmount = 0.05f,
    )
    fun blurDp(value:Float) = value.coerceIn(8f,24f)
}
