package local.personalos.android

import android.app.Application
import android.content.ContentResolver
import android.net.Uri
import android.provider.DocumentsContract
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.aipersonalos.backend.PersonalOsBackend
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import local.personalos.Action
import local.personalos.GlassDialog
import java.io.DataInputStream
import java.io.IOException
import java.security.DigestInputStream
import java.security.MessageDigest

internal class BackupSettingsModel(application: Application) : AndroidViewModel(application) {
    private val resolver = application.contentResolver
    private val backend = PersonalOsBackend.get(application)

    data class RestoreCandidate(val uri: Uri, val checksum: String)

    var restoreCandidate by mutableStateOf<RestoreCandidate?>(null)
        private set
    var progress by mutableStateOf<String?>(null)
        private set
    var status by mutableStateOf<String?>(null)
        private set
    var refreshVersion by mutableIntStateOf(0)
        private set

    fun exportBackup(uri: Uri) {
        if (progress != null) return
        runOperation("正在导出备份", "导出失败。请检查所选位置是否可写。") {
            val checksum = withContext(Dispatchers.IO) {
                checkDocumentUri(uri)
                try {
                    val output = resolver.openOutputStream(uri, "wt") ?: throw IOException("Cannot open destination")
                    output.use(backend::backupTo)
                } catch (error: Exception) {
                    // ACTION_CREATE_DOCUMENT allocates a new destination. Remove an incomplete export if supported.
                    runCatching { DocumentsContract.deleteDocument(resolver, uri) }
                    throw error
                }
            }
            status = "备份已保存。请保存 SHA-256，恢复时可用它核对文件。\n$checksum"
        }
    }

    fun inspectBackup(uri: Uri) {
        if (progress != null) return
        runOperation("正在读取备份", "无法读取备份。请选择导出的 SQLite 备份文件。") {
            val checksum = withContext(Dispatchers.IO) {
                val digest = MessageDigest.getInstance("SHA-256")
                DataInputStream(DigestInputStream(openBackup(uri).buffered(), digest)).use { input ->
                    val expectedHeader = "SQLite format 3\u0000".encodeToByteArray()
                    val header = ByteArray(expectedHeader.size)
                    input.readFully(header)
                    if (!header.contentEquals(expectedHeader)) throw IOException("Invalid SQLite file header")
                    val buffer = ByteArray(64 * 1024)
                    while (input.read(buffer) != -1) {
                        // DigestInputStream updates the digest as each block is read.
                    }
                }
                digest.digest().joinToString("") { "%02x".format(it) }
            }
            restoreCandidate = RestoreCandidate(uri, checksum)
        }
    }

    fun cancelRestore() {
        restoreCandidate = null
    }

    fun restoreBackup() {
        val candidate = restoreCandidate ?: return
        if (progress != null) return
        restoreCandidate = null
        runOperation("正在恢复备份", "恢复失败。请确认文件可读取且备份完整。") {
            withContext(Dispatchers.IO) {
                val input = openBackup(candidate.uri)
                try {
                    backend.restoreFrom(input, candidate.checksum, true)
                } finally {
                    // A provider close error does not undo a completed database restore.
                    runCatching { input.close() }
                }
            }
            refreshVersion++
            status = "备份已恢复。"
        }
    }

    fun filePickerUnavailable() {
        status = "系统文件选择器不可用。"
    }

    private fun openBackup(uri: Uri) =
        resolver.openInputStream(uri.also(::checkDocumentUri)) ?: throw IOException("Cannot open backup")

    private fun checkDocumentUri(uri: Uri) {
        if (uri.scheme != ContentResolver.SCHEME_CONTENT) throw IOException("Expected a document provider URI")
    }

    private fun runOperation(working: String, failure: String, execute: suspend () -> Unit) {
        status = null
        progress = working
        viewModelScope.launch {
            try {
                execute()
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
                status = failure
            } finally {
                progress = null
            }
        }
    }
}

@Composable
internal fun BackupSettings(
    model: BackupSettingsModel,
    chooseExport: () -> Unit,
    chooseRestore: () -> Unit,
) {
    HorizontalDivider()
    Text("本地备份与恢复", style = MaterialTheme.typography.titleSmall)
    Text("备份保存目标、任务和应用数据。百炼 API Key 由系统密钥库保管。", style = MaterialTheme.typography.bodySmall)
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Action("导出备份", chooseExport, model.progress == null)
        Action("恢复备份", chooseRestore, model.progress == null)
    }
    model.status?.let { status ->
        SelectionContainer { Text(status, style = MaterialTheme.typography.bodySmall) }
    }

    model.restoreCandidate?.let { candidate ->
        GlassDialog(
            onDismissRequest = model::cancelRestore,
            title = { Text("恢复此备份？") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("恢复会用备份内容替换当前数据库。请确认文件来源，并核对 SHA-256。")
                    SelectionContainer { Text(candidate.checksum, style = MaterialTheme.typography.bodySmall) }
                }
            },
            confirmButton = { Action("确认恢复", model::restoreBackup) },
            dismissButton = { Action("取消", model::cancelRestore) },
        )
    }
    model.progress?.let { progress ->
        GlassDialog(
            onDismissRequest = {},
            title = { Text(progress) },
            text = { LinearProgressIndicator(Modifier.fillMaxWidth()) },
            confirmButton = {},
        )
    }
}
