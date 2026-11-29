package local.personalos.android

import android.content.res.AssetManager
import android.net.Uri
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import java.io.IOException

internal class KnowledgeWebAssets(private val assets: AssetManager) : WebViewClient() {
    override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean =
        !request.isForMainFrame || !isWorkspaceDocument(request.url)

    override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
        val url = request.url
        // The built wallpaper renderer uses canvas data URLs for CSS backgrounds.
        if (!request.isForMainFrame && url.scheme == "data") return null
        if (request.method != "GET" || !isWorkspaceOrigin(url)) return missing(403, "Forbidden")

        val path = url.encodedPath.orEmpty()
        val mime = when {
            request.isForMainFrame && isWorkspaceDocument(url) -> "text/html"
            !request.isForMainFrame && packagedAsset.matches(path) -> mimeTypes[path.substringAfterLast('.')]
            else -> null
        } ?: return missing(404, "Not Found")

        return try {
            val body = assets.open("knowledge-web$path", AssetManager.ACCESS_STREAMING)
            val encoding = if (mime.startsWith("text/") || mime == "application/json") "UTF-8" else null
            WebResourceResponse(mime, encoding, 200, "OK", headers, body)
        } catch (_: IOException) {
            missing(404, "Not Found")
        }
    }

    private fun missing(status: Int, reason: String) = WebResourceResponse(
        "text/plain", "UTF-8", status, reason, headers, reason.byteInputStream(),
    )

    companion object {
        private const val HOST = "workspace.personalos.local"
        private const val DOCUMENT_PATH = "/index.html"
        const val START_URL = "https://$HOST$DOCUMENT_PATH"

        private val packagedAsset = Regex("/assets/(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)*[A-Za-z0-9_-][A-Za-z0-9_.-]*")
        private val mimeTypes = mapOf(
            "js" to "text/javascript",
            "mjs" to "text/javascript",
            "bcmap" to "application/octet-stream",
            "pfb" to "application/octet-stream",
            "ttf" to "font/ttf",
            "wasm" to "application/wasm",
            "css" to "text/css",
            "json" to "application/json",
            "jpg" to "image/jpeg",
            "jpeg" to "image/jpeg",
            "png" to "image/png",
            "webp" to "image/webp",
            "svg" to "image/svg+xml",
            "woff" to "font/woff",
            "woff2" to "font/woff2",
        )
        private val headers = mapOf(
            "Cache-Control" to "no-store",
            "X-Content-Type-Options" to "nosniff",
            "Content-Security-Policy" to "default-src 'none'; script-src 'self'; " +
                "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; " +
                "connect-src 'self'; frame-src 'none'; frame-ancestors 'none'; " +
                "worker-src 'self'; base-uri 'none'; form-action 'none'",
        )

        fun isWorkspaceDocument(url: Uri): Boolean =
            isWorkspaceOrigin(url) && url.encodedPath == DOCUMENT_PATH && url.encodedQuery == null

        private fun isWorkspaceOrigin(url: Uri): Boolean = url.scheme == "https" && url.encodedAuthority == HOST
    }
}
