package local.personalos

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.*

interface BackendTransport {
    fun request(method: String, path: String, body: String?, key: String?): String
    fun setCredential(secret: String, model: String)
}

internal class BackendError(val status: Int, val problem: JsonObject) : Exception(
    listOfNotNull(problem.string("detail"), problem.string("request_id")?.let { "请求编号 $it" }).joinToString(" · ").ifEmpty { "本地操作失败（$status）" },
)

internal fun JsonObject.string(key: String) = (this[key] as? JsonPrimitive)?.contentOrNull
internal fun JsonObject.int(key: String) = (this[key] as? JsonPrimitive)?.intOrNull
internal fun JsonObject.long(key: String) = (this[key] as? JsonPrimitive)?.longOrNull
internal fun JsonObject.flag(key: String) = (this[key] as? JsonPrimitive)?.booleanOrNull == true
internal fun JsonObject.objects(key: String) = (this[key] as? JsonArray).orEmpty().map { it.jsonObject }
internal fun version(revision: Int) = buildJsonObject { put("expected_revision", revision) }
internal val Priority.apiValue: String get() = when (this) {
    Priority.URGENT -> "urgent"
    Priority.HIGH -> "high"
    Priority.MEDIUM -> "normal"
    Priority.LOW -> "low"
}

internal class BackendApi(private val transport: BackendTransport) {
    suspend fun send(method: String, path: String, body: JsonObject? = null, key: String? = null): JsonElement = withContext(Dispatchers.IO) {
        val response = Json.parseToJsonElement(transport.request(method, "/api/v1$path", body?.toString(), key)).jsonObject
        val status = response.int("status") ?: error("本地后端响应无效")
        val raw = response.string("body").orEmpty()
        val content = if (raw.isBlank()) JsonNull else Json.parseToJsonElement(raw)
        if (status !in 200..299) throw BackendError(status, content as? JsonObject ?: JsonObject(emptyMap()))
        content
    }

    suspend fun get(path: String) = send("GET", path).jsonObject

    suspend fun list(path: String): List<JsonObject> = buildList {
        var offset = 0
        while (true) {
            val separator = if ('?' in path) '&' else '?'
            val page = send("GET", "$path${separator}limit=100&offset=$offset").jsonArray
            addAll(page.map { it.jsonObject })
            if (page.size < 100) break
            offset += page.size
        }
    }

    suspend fun saveCredential(secret: String, model: String) = withContext(Dispatchers.IO) {
        transport.setCredential(secret, model)
    }
}

internal fun JsonObject.asGoal(progress: JsonObject, color: Long) = Goal(
    id = getValue("id").jsonPrimitive.content,
    title = string("title").orEmpty(),
    due = string("deadline").orEmpty(),
    description = string("description").orEmpty(),
    color = color,
    revision = int("revision") ?: 0,
    status = string("status") ?: "active",
    percent = (progress["percent"] as? JsonPrimitive)?.floatOrNull,
    completed = progress.int("done_leaf_count") ?: 0,
    leafCount = progress.int("effective_leaf_count") ?: 0,
    criteria = string("success_criteria").orEmpty(),
    manualProgress = int("manual_progress"),
)

internal fun JsonObject.asTask(timezone: String) = Task(
    id = getValue("id").jsonPrimitive.content,
    title = string("title").orEmpty(),
    goalId = string("goal_id").orEmpty(),
    due = string("due_date").orEmpty(),
    status = when (string("status")) {
        "in_progress" -> Status.DOING
        "blocked" -> Status.BLOCKED
        "done" -> Status.DONE
        "canceled" -> Status.CANCELLED
        else -> Status.TODO
    },
    priority = Priority.entries.firstOrNull { it.apiValue == string("effective_priority") } ?: Priority.MEDIUM,
    minutes = (long("effective_estimated_minutes") ?: long("estimated_minutes") ?: 0).coerceAtMost(Int.MAX_VALUE.toLong()).toInt(),
    notes = string("description").orEmpty(),
    parentId = string("parent_id"),
    revision = int("revision") ?: 0,
    start = string("start_date").orEmpty(),
    estimated = long("estimated_minutes"),
    priorityMode = string("priority_mode") ?: "auto",
    blockedReason = string("blocked_reason").orEmpty(),
    manualProgress = int("manual_progress"),
    isParent = flag("is_parent"),
    completedDate = string("completed_at")?.let { localDateFromInstant(it, timezone) }.orEmpty(),
)
