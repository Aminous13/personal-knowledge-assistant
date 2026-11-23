package local.personalos

import com.haooz.softglass.GlassPreset
import com.haooz.softglass.GlassMaterialLevel
import com.haooz.softglass.chromeStyle
import kotlin.test.Test
import kotlin.test.assertEquals

class OriginalMaterialTest {
    @Test fun onlyExistingFogTintParametersChange() {
        assertEquals(GlassPreset.Default, OriginalMaterial.spec)
        assertEquals(GlassMaterialLevel.FROSTED, OriginalMaterial.level)
        for(isDark in listOf(true,false)) {
            val original=GlassPreset.Default.chromeStyle(GlassMaterialLevel.FROSTED,isDark)
            assertEquals(original,OriginalMaterial.style(isDark).copy(innerColorWhite=original.innerColorWhite,innerColorMix=original.innerColorMix,brightness=original.brightness,luminanceAmount=original.luminanceAmount))
        }
        assertEquals(1f,OriginalMaterial.style(true).alpha)
    }
    @Test fun geometryAndBlurComeFromOriginalTheme() {
        assertEquals(GlassPreset.Default.style.cornerRadius,OriginalMaterial.style(true).cornerRadius)
        assertEquals(GlassPreset.Default.style.liquidRefraction,OriginalMaterial.style(true).liquidRefraction)
        assertEquals(GlassPreset.Default.style.fill,OriginalMaterial.style(true).fill)
    }
    @Test fun blurIsBoundedWhileCoverageStaysComplete() {
        assertEquals(8f,OriginalMaterial.blurDp(0f))
        assertEquals(24f,OriginalMaterial.blurDp(50f))
        assertEquals(12f,OriginalMaterial.DefaultBlurDp)
        assertEquals(1f,OriginalMaterial.style(false).alpha)
    }
}
