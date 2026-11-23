@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)
package local.personalos

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.ImageComposeScene
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import com.haooz.softglass.*
import com.haooz.softglass.backdrop.backdrops.*
import com.haooz.softglass.backdrop.drawBackdrop
import com.haooz.softglass.backdrop.effects.blur
import com.haooz.softglass.backdrop.effects.runtimeShaderEffect
import com.haooz.softglass.glass.*
import com.haooz.softglass.shape.ContinuousRoundedRectangle
import java.io.File
import java.security.MessageDigest
import java.io.ByteArrayInputStream
import javax.imageio.ImageIO
import javax.swing.SwingUtilities
import kotlin.test.*

/** Optical integration test: independent upstream call versus the app's adapter. */
class MaterialRenderTest {
    @Test fun adapterMatchesDirectOriginalRenderAtThreeDensities() {
        var failure:Throwable?=null
        SwingUtilities.invokeAndWait {
            try {
                for(density in listOf(1f,1.5f,2f)) {
                    val reference=render(false,density)
                    val application=render(true,density)
                    assertContentEquals(reference,application,"Native rendered PNG differs at density $density")
                    File("build/material-proof").mkdirs()
                    File("build/material-proof/reference-$density.png").writeBytes(reference)
                    File("build/material-proof/application-$density.png").writeBytes(application)
                    val hash=MessageDigest.getInstance("SHA-256").digest(reference).joinToString(""){"%02x".format(it)}
                    println("density=$density original/application PNG SHA256=$hash")
                }
            } catch(t:Throwable) {failure=t}
        }
        failure?.let{throw it}
    }
    @Test fun frostedCoverageBlursDetailWithoutSharpBackgroundLeak() {
        var failure:Throwable?=null
        SwingUtilities.invokeAndWait {
            try {
                val bare=render(false,1f,bare=true)
                val before=render(false,1f,legacy=true)
                val after=render(true,1f)
                val oldDetail=detailEnergy(before)
                val newDetail=detailEnergy(after)
                assertTrue(backgroundError(bare,after)>0.0,"Frost must remain visible")
                assertTrue(newDetail>0.001,"Background color variation must remain visible")
                assertTrue(newDetail<oldDetail*0.65,"Fine background edges should be blurred: $newDetail versus $oldDetail")
                File("build/material-proof").mkdirs()
                File("build/material-proof/before.png").writeBytes(before)
                File("build/material-proof/after.png").writeBytes(after)
                File("build/material-proof/transparency.txt").writeText("Adjacent-pixel detail energy: before=$oldDetail after=$newDetail\nAlpha: 0.58 -> 1.0; blur: 6dp -> 12dp; lower existing fog tint parameters\n")
            } catch(t:Throwable) {failure=t}
        }
        failure?.let{throw it}
    }
    private fun detailEnergy(png:ByteArray):Double {
        val image=ImageIO.read(ByteArrayInputStream(png))
        var energy=0.0
        for(y in 80 until 180)for(x in 100 until 299)for(shift in listOf(0,8,16)) {
            val delta=((image.getRGB(x,y) shr shift)and 255)-((image.getRGB(x+1,y) shr shift)and 255)
            energy+=delta.toDouble()*delta
        }
        return energy/(100*199*3)
    }
    private fun backgroundError(bare:ByteArray,material:ByteArray):Double {
        val a=ImageIO.read(ByteArrayInputStream(bare));val b=ImageIO.read(ByteArrayInputStream(material))
        var error=0.0
        for(y in 80 until 180)for(x in 100 until 300)for(shift in listOf(0,8,16)) {
            val delta=((a.getRGB(x,y) shr shift)and 255)-((b.getRGB(x,y) shr shift)and 255)
            error+=delta.toDouble()*delta
        }
        return error/(100*200*3)
    }
    private fun render(adapter:Boolean,density:Float,legacy:Boolean=false,bare:Boolean=false):ByteArray {
        val scene=ImageComposeScene(width=(400*density).toInt(),height=(260*density).toInt(),density=Density(density)) {
            SoftGlassTheme(preset=GlassPreset.Default,level=GlassMaterialLevel.FROSTED,isDark=true) {
                val backdrop=rememberLayerBackdrop()
                Box(Modifier.fillMaxSize()) {
                    Canvas(Modifier.fillMaxSize().layerBackdrop(backdrop)) {
                        drawRect(Color(0xFF35494F))
                        val cell=32.dp.toPx()
                        repeat(16){x->repeat(12){y->if((x+y)%2==0)drawRect(Color(0xFFBDA67A),Offset(x*cell,y*cell),Size(cell,cell))}}
                        drawCircle(Color(0xFF8E4DB0),60.dp.toPx(),Offset(320.dp.toPx(),110.dp.toPx()))
                    }
                    val bounds=Modifier.padding(36.dp).fillMaxSize()
                    if(!bare) {
                    if(adapter)CompositionLocalProvider(LocalBackdrop provides backdrop){GlassSurface(bounds){}}
                    else {
                        val upstream=GlassPreset.Default.chromeStyle(GlassMaterialLevel.FROSTED,true)
                        val original=if(legacy)upstream.copy(alpha=0.58f) else upstream.copy(innerColorWhite=0.04f,innerColorMix=0.16f,brightness=0.02f,luminanceAmount=0.05f)
                        val panelBlur=if(legacy)LocalGlassBlurDp.current else LocalGlassPanelBlurDp.current
                        Column(bounds.drawBackdrop(backdrop,shape={ContinuousRoundedRectangle(original.cornerRadius)},effects={
                            blur(glassBlurRadiusForSigma(panelBlur.dp.toPx()))
                            val panelSize=size;val radius=original.cornerRadius.toPx();val pxDensity=this.density
                            runtimeShaderEffect("independent-upstream-reference",SOFT_GLASS_LIVE_SHADER,"content") {
                                applySoftGlass(original,panelSize.width,panelSize.height,radiusPx=radius,density=pxDensity)
                            }
                        }).padding(20.dp)){}
                    }
                    }
                }
            }
        }
        return try {
            repeat(4){scene.render(it*16_666_667L).close()}
            scene.render(100_000_000L).use{it.encodeToData()!!.use{data->data.bytes}}
        } finally {scene.close()}
    }
}
