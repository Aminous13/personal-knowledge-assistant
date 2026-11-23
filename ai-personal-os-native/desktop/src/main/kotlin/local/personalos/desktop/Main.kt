package local.personalos.desktop

import androidx.compose.runtime.*
import androidx.compose.ui.window.Window
import androidx.compose.ui.window.application
import androidx.compose.ui.window.rememberWindowState
import androidx.compose.ui.unit.dp
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import local.personalos.PersonalOS
import java.awt.event.WindowAdapter
import java.awt.event.WindowEvent

fun main(args: Array<String>) {
    DesktopBackend().use { backend ->
        if (args.contentEquals(arrayOf("--verify-backend"))) {
            val response = Json.parseToJsonElement(backend.request("GET", "/health", null, null)).jsonObject
            check(response.getValue("status").jsonPrimitive.int == 200)
            return
        }
        application(exitProcessOnExit = false) {
            Window(onCloseRequest = ::exitApplication, title = "Personal OS", state = rememberWindowState(width = 1320.dp, height = 900.dp)) {
                val host = window
                var foreground by remember(host) { mutableStateOf(host.isFocused) }
                DisposableEffect(host) {
                    val listener = object : WindowAdapter() {
                        override fun windowGainedFocus(event: WindowEvent) { foreground = true }
                        override fun windowLostFocus(event: WindowEvent) { foreground = false }
                    }
                    host.addWindowFocusListener(listener)
                    foreground = host.isFocused
                    onDispose { host.removeWindowFocusListener(listener) }
                }
                PersonalOS(backend, foreground = foreground)
            }
        }
    }
}
