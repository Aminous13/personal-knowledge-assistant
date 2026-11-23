package local.personalos.android

import android.content.ActivityNotFoundException
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts.CreateDocument
import androidx.activity.result.contract.ActivityResultContracts.OpenDocument
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.aipersonalos.backend.PersonalOsBackend
import local.personalos.BackendTransport
import local.personalos.PersonalOS
import local.personalos.initializeStorage
import java.time.LocalDate

class MainActivity : ComponentActivity() {
    private var foreground by mutableStateOf(false)
    private val backups by viewModels<BackupSettingsModel>()
    private val createBackup = registerForActivityResult(CreateDocument("application/vnd.sqlite3")) { uri ->
        uri?.let(backups::exportBackup)
    }
    private val openBackup = registerForActivityResult(OpenDocument()) { uri ->
        uri?.let(backups::inspectBackup)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        initializeStorage(this)
        val backend = PersonalOsBackend.get(applicationContext)
        val transport = object : BackendTransport {
            override fun request(method: String, path: String, body: String?, key: String?) =
                backend.request(method, path, body, key)

            override fun setCredential(secret: String, model: String) = backend.setCredential(secret, model)
        }
        setContent {
            PersonalOS(
                transport,
                foreground = foreground,
                dataSettings = {
                    BackupSettings(
                        backups,
                        chooseExport = {
                            openFilePicker { createBackup.launch("personal-os-${LocalDate.now()}.sqlite3") }
                        },
                        chooseRestore = {
                            openFilePicker { openBackup.launch(arrayOf("*/*")) }
                        },
                    )
                },
                refreshVersion = backups.refreshVersion,
            )
        }
    }

    override fun onResume() {
        super.onResume()
        foreground = true
    }

    override fun onPause() {
        foreground = false
        super.onPause()
    }

    private fun openFilePicker(launch: () -> Unit) {
        try {
            launch()
        } catch (_: ActivityNotFoundException) {
            backups.filePickerUnavailable()
        }
    }
}
