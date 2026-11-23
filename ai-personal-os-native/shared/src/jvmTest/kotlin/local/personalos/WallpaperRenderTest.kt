@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)

package local.personalos

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.ImageComposeScene
import androidx.compose.ui.Modifier
import java.io.ByteArrayInputStream
import java.io.File
import javax.imageio.ImageIO
import javax.swing.SwingUtilities
import kotlin.test.Test
import kotlin.test.assertTrue

class WallpaperRenderTest {
    @Test fun defaultPhotoFillsLandscapeAndPortrait() {
        SwingUtilities.invokeAndWait {
            for ((width, height) in listOf(960 to 540, 450 to 1000)) {
                val scene = ImageComposeScene(width, height) { Wallpaper(Modifier.fillMaxSize()) }
                val png = try {
                    scene.render(0L).close()
                    scene.render(16_666_667L).use { frame ->
                        checkNotNull(frame.encodeToData()).use { it.bytes }
                    }
                } finally {
                    scene.close()
                }
                val shot = ImageIO.read(ByteArrayInputStream(png))
                val top = shot.getRGB(width / 2, 0)
                val bottom = shot.getRGB(width / 2, height - 1)
                val center = shot.getRGB(width / 2, height / 2)
                assertTrue(listOf(top, bottom, center).all { (it ushr 24) == 255 }, "Wallpaper must fill ${width}×$height")
                assertTrue(listOf(top, bottom, center).toSet().size == 3, "Expected photo color at each sample")
                assertTrue(listOf(top, bottom).all { ((it ushr 16) and 255) < 170 }, "White borders should be excluded")
                File("build/wallpaper-proof").mkdirs()
                File("build/wallpaper-proof/${width}x$height.png").writeBytes(png)
            }
        }
    }
}
