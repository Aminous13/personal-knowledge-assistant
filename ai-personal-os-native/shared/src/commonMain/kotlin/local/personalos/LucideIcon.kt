package local.personalos

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.dp

// Lucide 0.468.0 SVG geometry, ISC; see licenses/LUCIDE-ISC.txt.
@Composable fun LucideIcon(index:Int,color:Color=Muted,modifier:Modifier=Modifier) {
    Canvas(modifier.size(20.dp)) {
        val stroke=Stroke(width=1.7f,cap=StrokeCap.Round,join=StrokeJoin.Round)
        withTransform({scale(size.width/24f,size.height/24f,pivot=Offset.Zero)}) {
            fun path(d:String)=drawPath(PathParser().parsePathString(d).toPath(),color,style=stroke)
            when(index) {
                0 -> listOf(floatArrayOf(3f,3f,7f,9f),floatArrayOf(14f,3f,7f,5f),floatArrayOf(14f,12f,7f,9f),floatArrayOf(3f,16f,7f,5f)).forEach{r->drawRoundRect(color,Offset(r[0],r[1]),Size(r[2],r[3]),CornerRadius(1f),style=stroke)}
                1 -> listOf(10f,6f,2f).forEach{r->drawCircle(color,r,Offset(12f,12f),style=stroke)}
                2 -> {drawRoundRect(color,Offset(3f,5f),Size(6f,6f),CornerRadius(1f),style=stroke);path("m3 17 2 2 4-4 M13 6h8 M13 12h8 M13 18h8")}
                3 -> {path("M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z");path("M20 3v4 M22 5h-4 M4 17v2 M5 18H3")}
                4 -> {drawRoundRect(color,Offset(3f,4f),Size(18f,18f),CornerRadius(2f),style=stroke);path("M8 2v4 M16 2v4 M3 10h18 M8 14h.01 M12 14h.01 M16 14h.01 M8 18h.01 M12 18h.01 M16 18h.01")}
            }
        }
    }
}
