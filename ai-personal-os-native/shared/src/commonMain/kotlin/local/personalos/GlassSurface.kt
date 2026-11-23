package local.personalos

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.unit.*
import com.haooz.softglass.*
import com.haooz.softglass.backdrop.GlassBackdrop
import com.haooz.softglass.backdrop.drawBackdrop
import com.haooz.softglass.backdrop.backdrops.layerBackdrop
import com.haooz.softglass.backdrop.effects.blur
import com.haooz.softglass.backdrop.effects.runtimeShaderEffect
import com.haooz.softglass.glass.*
import com.haooz.softglass.shape.ContinuousRoundedRectangle
import com.haooz.softglass.platform.isRuntimeShaderEffectSupported

val Ink=Color(0xFFEAE9EE)
val Muted=Color(0xFFB6B5C1)
val Gold=Color(0xFFE7D996)
val Mint=Color(0xFFA9DDC3)
val Lilac=Color(0xFFD4B9E8)
val LocalBackdrop=staticCompositionLocalOf<GlassBackdrop> { error("Missing backdrop") }
val LocalFrostBlur=compositionLocalOf { OriginalMaterial.DefaultBlurDp }

@Composable
fun GlassSurface(modifier:Modifier=Modifier,content:@Composable ColumnScope.()->Unit) {
    val backdrop=LocalBackdrop.current
    val level=LocalGlassMaterialLevel.current
    val style=OriginalMaterial.style(LocalGlassIsDark.current)
    val blur=OriginalMaterial.blurDp(LocalFrostBlur.current)
    Column(modifier.drawBackdrop(backdrop,shape={ContinuousRoundedRectangle(style.cornerRadius)},effects={
        if(level!=GlassMaterialLevel.NONE) {
            blur(glassBlurRadiusForSigma(blur.dp.toPx()))
            val panelSize=size; val pxDensity=density; val radius=style.cornerRadius.toPx()
            runtimeShaderEffect("personal-os-original-softglass",SOFT_GLASS_LIVE_SHADER,"content") {
                applySoftGlass(style,panelSize.width,panelSize.height,radiusPx=radius,density=pxDensity)
            }
        }
    }).padding(20.dp),content=content)
}

@Composable
fun Wallpaper(modifier:Modifier=Modifier,variant:Int=0) {
    if (variant == 0) {
        CloudWallpaper(modifier)
        return
    }
    Canvas(modifier) {
        drawRect(Brush.verticalGradient(listOf(Color(0xFF343D49),Color(0xFF1F2630),Color(0xFF333029))))
        val w=size.width;val h=size.height
        val mountain=Path().apply { moveTo(0f,h*.72f); lineTo(w*.16f,h*.18f); lineTo(w*.3f,h*.48f);lineTo(w*.49f,h*.08f);lineTo(w*.66f,h*.49f);lineTo(w*.8f,h*.2f);lineTo(w,h*.64f);lineTo(w,h);lineTo(0f,h);close() }
        drawPath(mountain,Brush.verticalGradient(listOf(Color(0xFF65717D),Color(0xFF141C25))))
        repeat(18) { i ->
            val x=w*(i/17f); val y=h*(.15f+(i%5)*.12f)
            drawCircle(if(i%3==0)Color(0xFFB6A375).copy(alpha=.07f) else Color(0xFF567F6D).copy(alpha=.09f),w*.16f,Offset(x,y))
        }
        val floor=Path().apply { moveTo(0f,h*.76f);lineTo(w,h*.66f);lineTo(w,h);lineTo(0f,h);close() }
        drawPath(floor,Brush.linearGradient(listOf(Color(0xFF4D3C3E),Color(0xFF1B2129))))
        repeat(12) { i -> drawLine(Color(0xFF161A20).copy(alpha=.35f),Offset(w*.5f,h*.68f),Offset(w*(i-2)/7f,h),3f) }
        if(variant==1) {
            val cell=w/16f
            repeat(16) { x -> repeat(12) { y -> if((x+y)%2==0)drawRect(Color.White.copy(alpha=.28f),Offset(x*cell,y*cell),androidx.compose.ui.geometry.Size(cell,cell)) } }
        }
        drawRect(Color.Black.copy(alpha=.12f))
    }
}

@Composable fun SectionTitle(title:String,detail:String?=null,action:(@Composable ()->Unit)?=null) {
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
        Column { Text(title,style=MaterialTheme.typography.titleMedium,color=Ink); if(detail!=null)Text(detail,color=Muted,style=MaterialTheme.typography.bodySmall) }
        action?.invoke()
    }
    Spacer(Modifier.height(16.dp))
}
@Composable fun SmallLabel(text:String,color:Color=Muted) { Text(text,color=color,style=MaterialTheme.typography.labelMedium) }
@Composable fun Action(text:String,onClick:()->Unit) { Action(text,onClick,true) }
@Composable fun Action(text:String,onClick:()->Unit,enabled:Boolean) { TextButton(onClick=onClick,enabled=enabled) { Text(text) } }
@Composable fun EmptyState(text:String) { Box(Modifier.fillMaxWidth().padding(28.dp)) { Text(text,color=Muted) } }
