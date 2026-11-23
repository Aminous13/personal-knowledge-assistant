package local.personalos

import androidx.compose.runtime.*
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.*
import kotlin.random.Random

@Serializable
private data class DisplaySettings(
    val glassBlurDp: Float = OriginalMaterial.DefaultBlurDp,
    val greetingDay: String = "",
    val greetingIndex: Int = 0,
    val recentGreetings: List<Int> = emptyList(),
)

data class CapacityDay(val available: Int, val allocated: Long, val taskIds: Set<String>)
internal data class WeeklyRule(val weekday: Int, val minutes: Int, val enabled: Boolean)
internal data class CapacityException(val date: String, val minutes: Int, val note: String, val revision: Int)
internal data class CapacitySettings(val revision: Int, val rules: List<WeeklyRule>, val exceptions: List<CapacityException>)
internal data class PendingConfirmation(val text: String, val accept: () -> Unit)

class AppState internal constructor(
    transport: BackendTransport,
    private val scope: CoroutineScope,
    private val dayForZone: (String) -> String,
    readDisplay: () -> String?,
    private val writeDisplay: (String) -> Unit,
) {
    constructor(transport: BackendTransport, scope: CoroutineScope) :
        this(transport, scope, ::dayInTimezone, ::loadLocal, ::saveLocal)

    private val api = BackendApi(transport)
    private var display = runCatching { readDisplay()?.let { Json.decodeFromString<DisplaySettings>(it) } }.getOrNull()
        ?: DisplaySettings()
    private var timezone = "Asia/Shanghai"
    var today by mutableStateOf(dayForZone(timezone))
        private set
    var data by mutableStateOf(Snapshot(tasks = emptyList(), goals = emptyList(), proposals = emptyList(),
        greetingIndex = display.greetingIndex, glassBlurDp = OriginalMaterial.blurDp(display.glassBlurDp)))
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var busy by mutableStateOf(false)
        private set
    var loaded by mutableStateOf(false)
        private set
    var capacities by mutableStateOf<Map<String, CapacityDay>>(emptyMap())
        private set
    var gapCount by mutableIntStateOf(0)
        private set
    internal var capacitySettings by mutableStateOf<CapacitySettings?>(null)
        private set
    var model by mutableStateOf("qwen3.7-plus")
        private set
    var keyConfigured by mutableStateOf(false)
        private set
    private val drafts = mutableStateMapOf<String, JsonObject?>()
    internal var planningGoalId by mutableStateOf("")
        private set
    internal val draft get() = drafts[planningGoalId]
    internal val planningLoaded get() = drafts.containsKey(planningGoalId)
    private val reviews = mutableStateMapOf<Pair<String, Int>, Map<String, JsonObject>>()
    internal val reviewDecisions: Map<String, JsonObject>
        get() = draft?.let { reviews[reviewKey(it)] }.orEmpty()
    internal var reminders by mutableStateOf<List<JsonObject>>(emptyList())
        private set
    internal var pendingConfirmation by mutableStateOf<PendingConfirmation?>(null)
        private set
    internal fun dismissConfirmation() { pendingConfirmation = null }
    var selectedTaskId by mutableStateOf<String?>(null)
    var selectedGoalId by mutableStateOf<String?>(null)
    var notice by mutableStateOf<String?>(null)
    var page by mutableIntStateOf(0)
    var showSearch by mutableStateOf(false)
    var showSettings by mutableStateOf(false)
    var collapsed by mutableStateOf(false)
    var showCreate by mutableStateOf(false)
    var createGoalId by mutableStateOf<String?>(null)
    var completeId by mutableStateOf<String?>(null)

    internal fun run(onSuccess: () -> Unit = {}, work: suspend () -> Unit) {
        if (busy) return
        busy = true
        scope.launch {
            try {
                work()
                onSuccess()
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                notice = if (error is BackendError || error is IllegalArgumentException) error.message else
                    "本地后端操作失败，请重试。"
            } finally {
                busy = false
            }
        }
    }

    fun refresh() = run { reload() }

    internal fun dayChanged() = dayForZone(timezone) != today

    internal fun clearAfterRestore() {
        drafts.clear()
        reviews.clear()
        selectedTaskId = null
        selectedGoalId = null
        planningGoalId = ""
        pendingConfirmation = null
        capacitySettings = null
        data = data.copy(goals = emptyList(), tasks = emptyList())
        capacities = emptyMap()
        reminders = emptyList()
        gapCount = 0
        loaded = false
        error = null
    }

    private suspend fun reload() {
        try {
            val nextZone = api.get("/settings").string("timezone") ?: "Asia/Shanghai"
            val nextDay = dayForZone(nextZone)
            val goals = api.list("/goals").map { raw ->
                val id = raw.string("id")
                val colors = listOf(0xFFEBD4A0L, 0xFFABDBC6L, 0xFFCEC4E7L)
                raw.asGoal(api.get("/goals/$id/progress"), colors[(id.hashCode() and Int.MAX_VALUE) % colors.size])
            }
            val tasks = goals.flatMap { goal -> api.list("/goals/${goal.id}/tasks").map { it.asTask(nextZone) } }
            val allocation = api.get("/availability/capacity?start_date=$nextDay&end_date=${shiftDay(nextDay, 6)}")
            val nextCapacity = allocation.objects("days").associate { day ->
                day.string("date").orEmpty() to CapacityDay(day.int("available_minutes") ?: 0,
                    day.long("allocated_minutes") ?: 0, (day["allocations"] as? JsonObject)?.keys.orEmpty())
            }
            val nextReminders = api.send("GET", "/reminders").jsonArray.map { it.jsonObject }
            val connection = api.get("/model-connection")
            timezone = nextZone
            today = nextDay
            capacities = nextCapacity
            gapCount = allocation.objects("gaps").size
            reminders = nextReminders
            model = connection.string("model_name") ?: "qwen3.7-plus"
            keyConfigured = connection.flag("configured")
            data = data.copy(goals = goals, tasks = tasks, capacity = capacities[today]?.available ?: 0)
            if (display.greetingDay != today) changeGreeting()
            if (goals.none { it.id == planningGoalId && it.status == "active" }) {
                planningGoalId = goals.firstOrNull { it.id == selectedGoalId && it.status == "active" }?.id
                    ?: goals.firstOrNull { it.status == "active" }?.id.orEmpty()
            }
            loaded = true
            error = null
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: Exception) {
            error = "无法读取本地工作区，请重试。"
        }
    }

    internal fun selectPlanningGoal(goalId: String) {
        planningGoalId = goalId
    }

    internal suspend fun refreshDraft(goalId: String) {
        val candidates = api.list("/planning/proposals?goal_id=$goalId")
        val current = drafts[goalId]?.string("id")
        val previous = candidates.firstOrNull { it.string("id") == current }
        val selected = previous?.takeIf { it.isActiveDraft() }
            ?: candidates.firstOrNull { it.isActiveDraft() } ?: previous ?: candidates.firstOrNull()
        val detail = selected?.string("id")?.let { api.get("/planning/proposals/$it") }
        setDraft(goalId, detail)
    }

    internal fun loadPlanningGoal(goalId: String) = run {
        if (goalId == planningGoalId) refreshDraft(goalId)
    }

    fun pollDraft() = run {
        val goalId = planningGoalId
        val id = drafts[goalId]?.string("id") ?: return@run
        setDraft(goalId, api.get("/planning/proposals/$id"))
    }

    private fun reviewKey(draft: JsonObject) = draft.string("id").orEmpty() to (draft.int("revision") ?: 0)

    private fun JsonObject.isActiveDraft() =
        string("generation_status") in listOf("pending", "running") || string("review_status") == "draft"

    private fun setDraft(goalId: String, detail: JsonObject?) {
        val old = drafts[goalId]
        if (old != null && (detail == null ||
                (old.string("id") == detail.string("id") &&
                    (reviewKey(old) != reviewKey(detail) || detail.string("review_status") != "draft")))) {
            reviews.remove(reviewKey(old))
        }
        drafts[goalId] = detail
    }

    internal fun decide(itemId: String, decision: JsonObject) {
        val current = draft ?: return
        if (current.string("review_status") != "draft" || current.objects("items").none { it.string("id") == itemId }) return
        val key = reviewKey(current)
        reviews[key] = reviews[key].orEmpty() + (itemId to decision)
    }

    private fun saveDisplay() {
        runCatching { writeDisplay(Json.encodeToString(display)) }.onFailure { notice = "显示设置保存失败。" }
    }

    fun changeGreeting() {
        val group = greetingGroup(today, data.tasks, localHour())
        val choices = (group * 7 until group * 7 + 7).filter { it !in display.recentGreetings.takeLast(5) }
        val index = choices.firstOrNull() ?: group * 7
        display = display.copy(greetingDay = today, greetingIndex = index,
            recentGreetings = (display.recentGreetings + index).takeLast(5))
        data = data.copy(greetingIndex = index)
        saveDisplay()
    }

    fun setGlassBlur(blur: Float) {
        display = display.copy(glassBlurDp = OriginalMaterial.blurDp(blur))
        data = data.copy(glassBlurDp = display.glassBlurDp)
        saveDisplay()
    }

    internal fun saveGoal(goal: Goal?, title: String, description: String, due: String, criteria: String, onSuccess: () -> Unit) =
        run {
            val body = buildJsonObject {
                put("title", title.trim())
                put("description", description.trim().takeIf { it.isNotEmpty() })
                put("deadline", due.trim().takeIf { it.isNotEmpty() })
                put("success_criteria", criteria.trim().takeIf { it.isNotEmpty() })
                goal?.let { put("expected_revision", it.revision) }
            }
            val result = if (goal == null) api.send("POST", "/goals", body) else api.send("PATCH", "/goals/${goal.id}", body)
            val row = result.jsonObject
            val previous = data.goals.firstOrNull { it.id == row.string("id") }
            val progress = buildJsonObject {
                put("percent", previous?.percent)
                put("done_leaf_count", previous?.completed ?: 0)
                put("effective_leaf_count", previous?.leafCount ?: 0)
            }
            val saved = row.asGoal(progress, previous?.color ?: 0xFFEBD4A0L)
            data = data.copy(goals = listOf(saved) + data.goals.filterNot { it.id == saved.id })
            selectedGoalId = saved.id
            onSuccess()
            reload()
        }

    fun closeGoal(goal: Goal, action: String) = run {
        api.send("POST", "/goals/${goal.id}/$action", buildJsonObject {
            put("expected_revision", goal.revision)
            put("confirmed", true)
        })
        reload()
    }

    private suspend fun writeWithCapacity(method: String, path: String, body: JsonObject?, onCommitted: (JsonElement) -> Unit) {
        suspend fun send(token: String? = null): JsonElement =
            if (token == null) api.send(method, path, body)
            else if (body != null) api.send(method, path, JsonObject(body + ("confirmation_token" to JsonPrimitive(token))))
            else api.send(method, "$path&confirmation_token=$token")

        suspend fun committed(result: JsonElement) {
            onCommitted(result)
            reload()
        }

        val result: JsonElement
        try {
            result = send()
        } catch (failure: BackendError) {
            val token = failure.problem.string("confirmation_token")
            if (token == null || failure.problem.string("code") != "CAPACITY_EXCEEDED") throw failure
            val lines = failure.problem.objects("gaps").take(6).map {
                "${it.string("start_date")} 至 ${it.string("end_date")} 缺 ${it.long("missing_minutes")} 分钟"
            }
            pendingConfirmation = PendingConfirmation(lines.joinToString("\n")) {
                run { committed(send(token)) }
            }
            return
        }
        committed(result)
    }

    internal fun saveTask(task: Task?, goalId: String, title: String, notes: String, start: String, due: String,
                          estimate: Long?, priority: Priority?, parent: Task?, confirmParent: Boolean, onSuccess: () -> Unit) = run {
        val body = buildJsonObject {
            put("title", title.trim())
            put("description", notes.trim().takeIf { it.isNotEmpty() })
            put("start_date", start.trim().takeIf { it.isNotEmpty() })
            put("due_date", due.trim().takeIf { it.isNotEmpty() })
            put("estimated_minutes", estimate)
            put("priority_mode", if (priority == null) "auto" else "manual")
            priority?.let { put("priority", it.apiValue) }
            task?.let { put("expected_revision", it.revision) }
            if (task == null && parent != null) {
                put("parent_id", parent.id)
                put("parent_revision", parent.revision)
                put("confirm_parent_conversion", confirmParent)
            }
        }
        val path = if (task == null) "/goals/$goalId/tasks" else "/tasks/${task.id}"
        writeWithCapacity(if (task == null) "POST" else "PATCH", path, body) { result ->
            val saved = result.jsonObject.asTask(timezone)
            data = data.copy(tasks = listOf(saved) + data.tasks.filterNot { it.id == saved.id })
            onSuccess()
        }
    }

    fun changeTaskStatus(task: Task, status: Status, reason: String = "") = run {
        val action = when (status) {
            Status.DONE -> "/complete"
            Status.CANCELLED -> "/cancel"
            Status.BLOCKED -> "/block"
            else -> ""
        }
        api.send(if (action.isEmpty()) "PATCH" else "POST", "/tasks/${task.id}$action", buildJsonObject {
            put("expected_revision", task.revision)
            when (status) {
                Status.DONE, Status.CANCELLED -> put("confirmed", true)
                Status.BLOCKED -> put("blocked_reason", reason.trim())
                else -> put("status", "in_progress")
            }
        })
        reload()
    }

    fun completeTask() {
        val task = data.tasks.firstOrNull { it.id == completeId } ?: return
        completeId = null
        changeTaskStatus(task, Status.DONE)
    }

    fun deleteTask(task: Task) = run {
        api.send("DELETE", "/tasks/${task.id}?expected_revision=${task.revision}")
        selectedTaskId = null
        reload()
    }

    internal fun loadCapacitySettings() = run {
        val rules = api.get("/availability/rules")
        val exceptions = api.send("GET", "/availability/exceptions").jsonArray.map { it.jsonObject.asException() }
        capacitySettings = CapacitySettings(rules.int("revision") ?: 0, rules.weeklyRules(), exceptions)
    }

    private fun JsonObject.weeklyRules() = objects("rules").map {
        WeeklyRule(it.int("weekday") ?: error("Missing weekday"), it.int("available_minutes") ?: 0, it.flag("enabled"))
    }

    private fun JsonObject.asException() =
        CapacityException(string("date").orEmpty(), int("available_minutes") ?: 0, string("note").orEmpty(), int("revision") ?: 0)

    internal fun setWeeklyRule(weekday: Int, minutes: Int?, enabled: Boolean) = run {
        val settings = capacitySettings ?: return@run
        val remaining = settings.rules.filterNot { it.weekday == weekday }
        val proposed = if (minutes == null) remaining else remaining + WeeklyRule(weekday, minutes, enabled)
        val body = buildJsonObject {
            put("expected_revision", settings.revision)
            putJsonArray("rules") {
                proposed.sortedBy { it.weekday }.forEach { rule ->
                    add(buildJsonObject {
                        put("weekday", rule.weekday)
                        put("available_minutes", rule.minutes)
                        put("enabled", rule.enabled)
                    })
                }
            }
        }
        writeWithCapacity("PUT", "/availability/rules", body) { result ->
            val saved = result.jsonObject
            capacitySettings = settings.copy(revision = saved.int("revision") ?: settings.revision, rules = saved.weeklyRules())
            notice = "星期规则已保存"
        }
    }

    internal fun setCapacityException(date: String, minutes: Int?, note: String) = run {
        val settings = capacitySettings ?: return@run
        val old = settings.exceptions.firstOrNull { it.date == date }
        val remaining = settings.exceptions.filterNot { it.date == date }
        if (minutes == null) {
            if (old == null) return@run
            writeWithCapacity("DELETE", "/availability/exceptions/$date?expected_revision=${old.revision}", null) {
                capacitySettings = settings.copy(exceptions = remaining)
                notice = "日期例外已移除"
            }
        } else {
            val body = buildJsonObject {
                put("expected_revision", old?.revision ?: 0)
                put("available_minutes", minutes)
                put("note", note.trim().ifBlank { null })
            }
            writeWithCapacity("PUT", "/availability/exceptions/$date", body) { result ->
                capacitySettings = settings.copy(exceptions = (remaining + result.jsonObject.asException()).sortedBy { it.date })
                notice = "日期例外已保存"
            }
        }
    }

    fun saveModel(secret: String, modelName: String, onSuccess: () -> Unit) = run(onSuccess) {
        if (secret.isNotBlank()) {
            api.saveCredential(secret.trim(), modelName)
        } else {
            val connection = api.get("/model-connection")
            api.send("PUT", "/model-connection", buildJsonObject {
                put("expected_revision", connection.int("revision") ?: 0)
                put("model_name", modelName)
            })
        }
        reload()
        notice = "百炼设置已保存"
    }

    fun testModel() = run {
        val result = api.send("POST", "/model-connection/test").jsonObject
        notice = if (result.flag("connected")) "百炼连接通过" else "百炼连接失败"
    }

    fun acknowledgeReminder(id: String) = run {
        api.send("POST", "/reminders/$id/acknowledge")
        reload()
    }

    fun generate(goalId: String, mode: String, note: String) = run {
        require(goalId.isNotEmpty()) { "请先选择目标" }
        val result = api.send("POST", "/planning/proposals", buildJsonObject {
            put("goal_id", goalId)
            put("mode", mode)
            if (note.isNotBlank()) put("planning_note", note.trim())
        }, requestKey())
        setDraft(goalId, result.jsonObject)
    }

    fun changeDraft(action: String) = run {
        val current = draft ?: return@run
        val key = if (action == "retry") requestKey() else null
        val goalId = planningGoalId
        val detail = api.send("POST", "/planning/proposals/${current.string("id")}/$action",
            version(current.int("revision") ?: 0), key).jsonObject
        setDraft(goalId, detail)
    }

    internal fun applyDraft(decisions: Map<String, JsonObject>, confirmedParents: Map<String, Int>) = run {
        val current = draft ?: return@run
        val goalId = planningGoalId
        val applied = api.send("POST", "/planning/proposals/${current.string("id")}/apply", buildJsonObject {
            put("expected_revision", current.int("revision") ?: 0)
            put("decisions", JsonArray(decisions.values.toList()))
            put("parent_confirmations", buildJsonObject { confirmedParents.forEach { (id, revision) -> put(id, revision) } })
        }, requestKey()).jsonObject
        val reviewedItems = current.objects("items").map { item ->
            val decision = decisions[item.string("id")]
            val status = decision?.string("decision") ?: "reject"
            val changes = decision?.get("changes") ?: if (status == "accept") item["proposed_changes"] else null
            JsonObject(item + mapOf("review_decision" to JsonPrimitive(status), "reviewed_changes" to (changes ?: JsonNull)))
        }
        val detail = mapOf(
            "review_status" to JsonPrimitive("applied"),
            "revision" to (applied["revision"] ?: current.getValue("revision")),
            "items" to JsonArray(reviewedItems),
        )
        setDraft(goalId, JsonObject(current + detail))
        notice = "已应用选中的建议"
        reload()
        try {
            refreshDraft(goalId)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: Exception) {
            notice = "已应用选中的建议，草案详情暂时无法刷新。"
        }
    }

    fun goalName(id: String) = data.goals.firstOrNull { it.id == id }?.title ?: "请选择目标"

    private fun requestKey() = Random.nextBytes(16).joinToString("") { (it.toInt() and 255).toString(16).padStart(2, '0') }
}
