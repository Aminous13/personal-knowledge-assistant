package local.personalos

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.BiasAlignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.painter.BitmapPainter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize

internal const val CLOUD_WALLPAPER_ASSET = "wallpapers/clouds.jpg"
internal expect fun loadCloudWallpaper(): ImageBitmap

@Composable
internal fun CloudWallpaper(modifier: Modifier) {
    val photo = remember {
        val bitmap = loadCloudWallpaper()
        // Exclude the white matte in the source JPEG while leaving the photo file intact.
        val border = 38
        BitmapPainter(bitmap, IntOffset(0, border), IntSize(bitmap.width, bitmap.height - border * 2))
    }
    Box(modifier) {
        Image(
            painter = photo,
            contentDescription = null,
            modifier = Modifier.matchParentSize(),
            contentScale = ContentScale.Crop,
            alignment = BiasAlignment(horizontalBias = 0f, verticalBias = -0.28f),
        )
        Box(Modifier.matchParentSize().background(Color.Black.copy(alpha = 0.26f)))
    }
}
