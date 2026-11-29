package local.personalos.android

import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.os.Process
import android.provider.DocumentsContract
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebSettings
import android.webkit.WebView
import android.widget.FrameLayout
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts.OpenDocument
import androidx.activity.result.contract.ActivityResultContracts.CreateDocument
import java.nio.charset.CodingErrorAction
import androidx.core.graphics.Insets
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.lifecycle.lifecycleScope
import com.aipersonalos.backend.PersonalOsBackend
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

class KnowledgeActivity : ComponentActivity() {
    private lateinit var workspace: WebView
    private var pendingFileChoice: ValueCallback<Array<Uri>>? = null
    private var answering = false
    private data class BackupRequest(val id: String, var bytes: ByteArray? = null)
    private var pendingBackup: BackupRequest? = null
    private var awaitingBackupPicker = false
    private val saveBackup = registerForActivityResult(CreateDocument("application/json")) { uri ->
        awaitingBackupPicker = false
        val request = pendingBackup
        if (request != null) {
            if (uri == null) {
                finishBackup(request, false, cancelled = true)
            } else if (uri.scheme != "content") {
                finishBackup(request, false)
            } else {
                lifecycleScope.launch {
                    val saved = withContext(Dispatchers.IO) {
                        try {
                            val bytes = request.bytes ?: return@withContext false
                            contentResolver.openOutputStream(uri, "wt")?.use { output ->
                                output.write(bytes)
                                output.flush()
                            } ?: return@withContext false
                            true
                        } catch (_: Exception) {
                            false
                        }
                    }
                    finishBackup(request, saved)
                }
            }
        }
    }

    private fun sendBackupReply(id: String, ok: Boolean, cancelled: Boolean = false) {
        if (isFinishing || isDestroyed || !showsWorkspace(workspace)) return
        val result = JSONObject().put("ok", ok)
        if (cancelled) result.put("cancelled", true)
        workspace.evaluateJavascript(
            "window.__personalOsBackupReply?.(${JSONObject.quote(id)}, $result)", null,
        )
    }

    private fun finishBackup(request: BackupRequest, ok: Boolean, cancelled: Boolean = false) {
        if (pendingBackup !== request) return
        pendingBackup = null
        request.bytes = null
        sendBackupReply(request.id, ok, cancelled)
    }
    private val requestNotifications = registerForActivityResult(androidx.activity.result.contract.ActivityResultContracts.RequestPermission()) { sendReminderStatus() }
    private fun sendReminderStatus() {
        if (!isFinishing && !isDestroyed && showsWorkspace(workspace)) workspace.evaluateJavascript("window.__personalOsReminderReply?.(" + JSONObject().put("permission", if (NativeReminders.allowed(this)) "granted" else "denied").toString() + ")", null)
    }
    private val chooseDocument = registerForActivityResult(OpenDocument()) { uri ->
        val result = uri?.takeIf(::isGrantedDocument)
        if (uri != null && result == null) showMessage("所选文件无法读取。")
        completeFileChoice(result)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        awaitingBackupPicker = savedInstanceState?.getBoolean(BACKUP_PICKER_STATE) == true
        WindowCompat.setDecorFitsSystemWindows(window, false)
        val background = Color.rgb(21, 35, 53)
        val container = FrameLayout(this).apply { setBackgroundColor(background) }
        val insetTypes = WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout() or
            WindowInsetsCompat.Type.ime()
        ViewCompat.setOnApplyWindowInsetsListener(container) { view, insets ->
            val padding = insets.getInsets(insetTypes)
            view.setPadding(padding.left, padding.top, padding.right, padding.bottom)
            WindowInsetsCompat.Builder(insets).setInsets(insetTypes, Insets.NONE).build()
        }
        WindowCompat.getInsetsController(window, container).apply {
            isAppearanceLightStatusBars = false
            isAppearanceLightNavigationBars = false
        }

        workspace = WebView(this).apply {
            setBackgroundColor(background)
            configureLocalWorkspace()
            webViewClient = KnowledgeWebAssets(assets)
            webChromeClient = documentChooser()
            addJavascriptInterface(WorkspaceHost(), "PersonalOsHost")
        }
        container.addView(workspace, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.MATCH_PARENT,
        ))
        setContentView(container)

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (workspace.canGoBack()) {
                    workspace.goBack()
                    return
                }
                isEnabled = false
                try {
                    onBackPressedDispatcher.onBackPressed()
                } finally {
                    isEnabled = true
                }
            }
        })

        if (savedInstanceState?.getBundle(HISTORY_STATE)?.let(workspace::restoreState) == null) {
            workspace.loadUrl(KnowledgeWebAssets.START_URL + if (intent.getBooleanExtra("openTasks", false)) "#/tasks" else "")
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (intent.getBooleanExtra("openTasks", false) && showsWorkspace(workspace)) workspace.evaluateJavascript("location.hash='/tasks'", null)
    }

    @Suppress("DEPRECATION")
    private fun WebView.configureLocalWorkspace() {
        settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            allowFileAccessFromFileURLs = false
            allowUniversalAccessFromFileURLs = false
            javaScriptCanOpenWindowsAutomatically = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            setSupportMultipleWindows(false)
        }
    }

    private fun documentChooser() = object : WebChromeClient() {
        override fun onShowFileChooser(
            webView: WebView,
            filePathCallback: ValueCallback<Array<Uri>>,
            fileChooserParams: FileChooserParams,
        ): Boolean {
            if (!showsWorkspace(webView) || fileChooserParams.mode != FileChooserParams.MODE_OPEN ||
                fileChooserParams.isCaptureEnabled || pendingFileChoice != null || pendingBackup != null || awaitingBackupPicker
            ) {
                filePathCallback.onReceiveValue(null)
                return true
            }

            pendingFileChoice = filePathCallback
            try {
                // Some document providers expose Markdown as a generic binary MIME type.
                // The Vue editor validates text/PDF filename, size and parsed content before import.
                chooseDocument.launch(arrayOf("text/*", "application/pdf", "application/json", "application/octet-stream"))
            } catch (_: ActivityNotFoundException) {
                completeFileChoice(null)
                showMessage("系统文件选择器不可用。")
            }
            return true
        }
    }

    private fun isGrantedDocument(uri: Uri): Boolean =
        uri.scheme == "content" && DocumentsContract.isDocumentUri(this, uri) &&
            checkUriPermission(uri, Process.myPid(), Process.myUid(), Intent.FLAG_GRANT_READ_URI_PERMISSION) ==
            PackageManager.PERMISSION_GRANTED

    private fun completeFileChoice(uri: Uri?) {
        val callback = pendingFileChoice
        pendingFileChoice = null
        callback?.onReceiveValue(uri?.let { arrayOf(it) })
    }

    private fun showMessage(message: String) = Toast.makeText(this, message, Toast.LENGTH_SHORT).show()

    private fun showsWorkspace(webView: WebView): Boolean =
        webView.url?.let { KnowledgeWebAssets.isWorkspaceDocument(Uri.parse(it)) } == true

    private inner class WorkspaceHost {
        @JavascriptInterface
        fun exportBackup(id: String, body: String) {
            if (!ANSWER_ID.matches(id)) return
            runOnUiThread {
                if (isFinishing || isDestroyed || !showsWorkspace(workspace)) return@runOnUiThread
                if (pendingBackup != null || awaitingBackupPicker || pendingFileChoice != null ||
                    body.length > MAX_BACKUP_BYTES) {
                    sendBackupReply(id, false)
                    return@runOnUiThread
                }
                val request = BackupRequest(id)
                pendingBackup = request
                lifecycleScope.launch {
                    val bytes = withContext(Dispatchers.IO) {
                        try {
                            val encoder = Charsets.UTF_8.newEncoder()
                                .onMalformedInput(CodingErrorAction.REPORT)
                                .onUnmappableCharacter(CodingErrorAction.REPORT)
                            val encoded = encoder.encode(java.nio.CharBuffer.wrap(body))
                            require(encoded.remaining() <= MAX_BACKUP_BYTES)
                            val data = JSONObject(body)
                            require(data.getString("format") == "personal-os-export" && data.opt("version") is Number && data.getDouble("version") == 1.0)
                            ByteArray(encoded.remaining()).also { encoded.get(it) }
                        } catch (_: Exception) {
                            null
                        }
                    }
                    if (pendingBackup !== request) return@launch
                    if (bytes == null || !showsWorkspace(workspace)) {
                        finishBackup(request, false)
                        return@launch
                    }
                    request.bytes = bytes
                    try {
                        awaitingBackupPicker = true
                        saveBackup.launch("PersonalOS-backup.json")
                    } catch (_: Exception) {
                        awaitingBackupPicker = false
                        finishBackup(request, false)
                    }
                }
            }
        }

        @JavascriptInterface
        fun reminderStatus() { runOnUiThread { sendReminderStatus() } }
        @JavascriptInterface
        fun requestReminderPermission() { runOnUiThread {
            if (!showsWorkspace(workspace)) return@runOnUiThread
            if (android.os.Build.VERSION.SDK_INT >= 33) requestNotifications.launch(android.Manifest.permission.POST_NOTIFICATIONS) else sendReminderStatus()
        } }
        @JavascriptInterface
        fun syncReminders(body: String) {
            if (body.length > 131072) return
            runOnUiThread {
                if (!isFinishing && !isDestroyed && showsWorkspace(workspace)) {
                    try { NativeReminders.sync(this@KnowledgeActivity, body) } catch (_: Exception) { }
                    sendReminderStatus()
                }
            }
        }
        @JavascriptInterface
        fun openWorkspace() {
            runOnUiThread {
                if (!isFinishing && !isDestroyed && showsWorkspace(workspace)) {
                    startActivity(Intent(this@KnowledgeActivity, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP))
                }
            }
        }

        @JavascriptInterface
        fun requestKnowledge(id: String, body: String) {
            if (!ANSWER_ID.matches(id) || body.length > 65536) return
            runOnUiThread {
                if (isFinishing || isDestroyed || !showsWorkspace(workspace)) return@runOnUiThread
                if (answering) {
                    sendKnowledgeReply(id, KNOWLEDGE_ERROR)
                    return@runOnUiThread
                }
                answering = true
                lifecycleScope.launch {
                    try {
                        val response = withContext(Dispatchers.IO) {
                            try {
                                PersonalOsBackend.get(applicationContext)
                                    .knowledgeRequest(body)
                            } catch (_: Exception) {
                                KNOWLEDGE_ERROR
                            }
                        }
                        sendKnowledgeReply(id, response)
                    } finally {
                        answering = false
                    }
                }
            }
        }
    }

    private fun sendKnowledgeReply(id: String, response: String) {
        if (isFinishing || isDestroyed || !showsWorkspace(workspace)) return
        val reply = JSONObject.quote(response).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
        workspace.evaluateJavascript("window.__personalOsKnowledgeReply?.(${JSONObject.quote(id)}, $reply)", null)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putBoolean(BACKUP_PICKER_STATE, awaitingBackupPicker)
        val history = Bundle()
        workspace.saveState(history)
        outState.putBundle(HISTORY_STATE, history)
        super.onSaveInstanceState(outState)
    }

    override fun onDestroy() {
        pendingBackup?.let { finishBackup(it, false, cancelled = true) }
        completeFileChoice(null)
        workspace.removeJavascriptInterface("PersonalOsHost")
        (workspace.parent as? FrameLayout)?.removeView(workspace)
        workspace.destroy()
        super.onDestroy()
    }

    private companion object {
        const val MAX_BACKUP_BYTES = 20 * 1024 * 1024
        const val BACKUP_PICKER_STATE = "backup-picker-awaiting-result"
        const val HISTORY_STATE = "knowledge-web-history"
        val ANSWER_ID = Regex("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
        const val KNOWLEDGE_ERROR = """{"status":503,"body":"{\"code\":\"MODEL_UNAVAILABLE\"}"}"""
    }
}
