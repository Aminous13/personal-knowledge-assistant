package local.personalos.desktop

import kotlinx.serialization.json.*
import local.personalos.BackendTransport
import java.io.BufferedWriter
import java.nio.file.Files
import java.nio.file.Path
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

internal class DesktopBackend : BackendTransport, AutoCloseable {
    private class Child(val process: Process) {
        val input: BufferedWriter = process.outputWriter(Charsets.UTF_8)
        val responses = LinkedBlockingQueue<String>()

        init {
            thread(name = "Personal OS backend responses", isDaemon = true) {
                try {
                    process.inputReader(Charsets.UTF_8).useLines { lines -> lines.forEach { responses.put(it) } }
                } finally {
                    responses.offer("")
                }
            }
        }
    }

    private var child: Child? = null

    private fun start(): Child {
        val jar = Path.of(DesktopBackend::class.java.protectionDomain.codeSource.location.toURI())
        val bundled = jar.parent.resolve("backend")
        val workingDir = Path.of("").toAbsolutePath()
        val source = sequenceOf(workingDir, workingDir.parent, workingDir.parent?.parent)
            .filterNotNull().map { it.resolve("backend") }
            .firstOrNull { Files.isRegularFile(it.resolve("app/desktop_bridge.py")) }
        val builder = if (Files.isRegularFile(bundled.resolve("python.exe"))) {
            ProcessBuilder(bundled.resolve("python.exe").toString(), "-I", "-X", "utf8", "-B", "-u", "-m", "app.desktop_bridge")
                .directory(bundled.toFile())
        } else {
            checkNotNull(source) { "找不到已打包的本地后端。" }
            ProcessBuilder(source.resolve(".venv/Scripts/python.exe").toString(), "-X", "utf8", "-B", "-u", "-m", "app.desktop_bridge")
                .directory(source.toFile())
        }
        val logs = Path.of(System.getenv("LOCALAPPDATA") ?: System.getProperty("user.home"), "AI Personal OS")
        Files.createDirectories(logs)
        builder.redirectError(ProcessBuilder.Redirect.appendTo(logs.resolve("backend.log").toFile()))
        return Child(builder.start()).also { child = it }
    }

    @Synchronized
    private fun exchange(command: JsonObject): String {
        val worker = child?.takeIf { it.process.isAlive } ?: start()
        try {
            worker.input.write(command.toString())
            worker.input.newLine()
            worker.input.flush()
            return worker.responses.poll(90, TimeUnit.SECONDS)?.takeIf { it.isNotBlank() }
                ?: error("本地后端没有响应。")
        } catch (failure: Exception) {
            worker.process.destroyForcibly()
            child = null
            throw failure
        }
    }

    override fun request(method: String, path: String, body: String?, key: String?) = exchange(buildJsonObject {
        put("method", method)
        put("path", path)
        body?.let { put("body", it) }
        key?.let { put("key", it) }
    })

    override fun setCredential(secret: String, model: String) {
        val reply = exchange(buildJsonObject {
            put("operation", "setCredential")
            put("secret", secret)
            put("model", model)
        })
        val response = Json.parseToJsonElement(reply).jsonObject
        if (response["status"]?.jsonPrimitive?.intOrNull != 204) {
            val detail = response["body"]?.jsonPrimitive?.contentOrNull?.let { Json.parseToJsonElement(it).jsonObject["detail"] }
            throw IllegalArgumentException(detail?.jsonPrimitive?.contentOrNull ?: "系统凭据保存失败。")
        }
    }

    @Synchronized
    override fun close() {
        val worker = child ?: return
        child = null
        runCatching { worker.input.close() }
        if (!worker.process.waitFor(5, TimeUnit.SECONDS)) worker.process.destroyForcibly()
    }
}
