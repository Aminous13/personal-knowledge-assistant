package local.personalos

import android.content.Context
import android.graphics.BitmapFactory
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import java.time.LocalDate
import java.time.LocalTime
import java.io.File

private lateinit var appContext:Context
fun initializeStorage(context:Context) { appContext=context.applicationContext }
internal actual fun loadCloudWallpaper(): ImageBitmap = appContext.assets.open(CLOUD_WALLPAPER_ASSET).use { source ->
    checkNotNull(BitmapFactory.decodeStream(source)) { "Invalid wallpaper asset: $CLOUD_WALLPAPER_ASSET" }.asImageBitmap()
}
actual fun currentDay():String = LocalDate.now().toString()
actual fun dayInTimezone(timezone: String) = LocalDate.now(java.time.ZoneId.of(timezone)).toString()
actual fun shiftDay(date:String,days:Int):String = LocalDate.parse(date).plusDays(days.toLong()).toString()
actual fun localHour():Int = LocalTime.now().hour
actual fun dayOfWeek(date:String):Int = LocalDate.parse(date).dayOfWeek.value
actual fun localDateFromInstant(value: String, timezone: String): String = java.time.Instant.parse(value).atZone(java.time.ZoneId.of(timezone)).toLocalDate().toString()
actual fun loadLocal():String? = File(appContext.filesDir,"display.json").let { if(it.exists()) it.readText() else null }
actual fun saveLocal(value:String) {
    val target=File(appContext.filesDir,"display.json")
    val temp=File(appContext.filesDir,"display.tmp")
    temp.writeText(value)
    check(temp.renameTo(target)) { "无法写入本地文件" }
}
