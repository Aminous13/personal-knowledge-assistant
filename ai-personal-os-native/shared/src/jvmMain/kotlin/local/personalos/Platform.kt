package local.personalos

import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.toComposeImageBitmap
import java.time.LocalDate
import java.time.LocalTime
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import org.jetbrains.skia.Image

internal actual fun loadCloudWallpaper(): ImageBitmap {
    val bytes = checkNotNull(ImageBitmap::class.java.getResourceAsStream("/$CLOUD_WALLPAPER_ASSET")) {
        "Missing wallpaper asset: $CLOUD_WALLPAPER_ASSET"
    }.use { it.readBytes() }
    return Image.makeFromEncoded(bytes).use { it.toComposeImageBitmap() }
}

actual fun currentDay():String = LocalDate.now().toString()
actual fun dayInTimezone(timezone: String) = LocalDate.now(java.time.ZoneId.of(timezone)).toString()
actual fun shiftDay(date:String,days:Int):String = LocalDate.parse(date).plusDays(days.toLong()).toString()
actual fun localHour():Int = LocalTime.now().hour
actual fun dayOfWeek(date:String):Int = LocalDate.parse(date).dayOfWeek.value
actual fun localDateFromInstant(value: String, timezone: String): String = java.time.Instant.parse(value).atZone(java.time.ZoneId.of(timezone)).toLocalDate().toString()
private fun localPath():Path = Path.of(System.getenv("LOCALAPPDATA") ?: System.getProperty("user.home"),"AI Personal OS","display.json")
actual fun loadLocal():String? = localPath().let { if(Files.exists(it)) Files.readString(it) else null }
actual fun saveLocal(value:String) {
    val target=localPath(); Files.createDirectories(target.parent)
    val temp=target.resolveSibling("state.tmp")
    Files.writeString(temp,value)
    try { Files.move(temp,target,StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING) }
    catch(e:java.nio.file.AtomicMoveNotSupportedException) { Files.move(temp,target,StandardCopyOption.REPLACE_EXISTING) }
}
