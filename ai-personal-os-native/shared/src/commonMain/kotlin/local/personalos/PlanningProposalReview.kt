package local.personalos

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.serialization.json.*

private val modes = listOf("decompose" to "拆解任务", "schedule" to "安排时间", "replan" to "重新规划")
private fun operationName(operation: String?) = when (operation) {
    "create" -> "新建任务"
    "update" -> "修改任务"
    "reschedule" -> "调整日期"
    else -> "取消任务"
}

@Composable fun PlanningProposalReview(state: AppState) {
    val activeGoals = state.data.goals.filter { it.status == "active" }
    val goalId = state.planningGoalId
    var mode by remember(goalId) { mutableStateOf(0) }
    var note by remember(goalId) { mutableStateOf("") }
    val draft = state.draft
    val id = draft?.string("id")
    val generation = draft?.string("generation_status")
    val review = draft?.string("review_status")
    val awaiting = generation in listOf("pending", "running")
    val decisions = state.reviewDecisions
    val accepted = decisions.filterValues { it.string("decision") in listOf("accept", "modified_accept") }
    val items = draft?.objects("items").orEmpty()
    var editing by remember(id) { mutableStateOf<JsonObject?>(null) }
    var confirming by remember(id) { mutableStateOf(false) }

    fun decide(itemId: String, value: String, changes: JsonObject? = null) {
        state.decide(itemId, buildJsonObject {
            put("item_id", itemId)
            put("decision", value)
            changes?.let { put("changes", it) }
        })
    }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        GlassSurface(Modifier.fillMaxWidth()) {
            SectionTitle("百炼规划")
            if (!state.keyConfigured) Action("配置百炼 API Key") { state.showSettings = true }
            Picker("规划目标", state.goalName(goalId), activeGoals.map { it.title }, { index ->
                index?.let { state.selectPlanningGoal(activeGoals[it].id) }
            }, allowAll = false)
            Picker("规划方式", modes[mode].second, modes.map { it.second }, { index ->
                index?.let { mode = it }
            }, allowAll = false)
            OutlinedTextField(note, { note = it }, label = { Text("规划要求（可选）") }, modifier = Modifier.fillMaxWidth())
            Action("生成草案", { state.generate(goalId, modes[mode].first, note) },
                state.planningLoaded && !state.busy && !awaiting && review != "draft" && state.keyConfigured && goalId.isNotBlank() && note.length <= 2000)
            if (goalId.isNotEmpty() && !state.planningLoaded) {
                Action("读取此目标的草案", { state.loadPlanningGoal(goalId) }, !state.busy)
            }
        }
        if (draft == null) {
            EmptyState("还没有规划草案")
        } else GlassSurface(Modifier.fillMaxWidth()) {
            val status = when {
                review == "applied" -> "已应用"
                review == "discarded" -> "已丢弃"
                review == "draft" -> "等待审核"
                generation == "pending" -> "正在排队"
                generation == "running" -> "正在生成"
                generation == "canceled" -> "已取消"
                generation == "interrupted" -> "生成中断"
                else -> "生成失败"
            }
            SectionTitle(status, state.goalName(draft.string("goal_id").orEmpty()))
            draft.string("last_error_summary")?.let { Text(it, color = Gold) }
            (draft["result_summary"] as? JsonObject)?.let { result ->
                result.string("summary")?.let { Text(it) }
                result.string("goal_suggestion")?.let { Text("目标建议 · $it", color = Muted) }
            }
            Row {
                if (generation == "pending") Action("取消生成", { state.changeDraft("cancel") }, !state.busy)
                if (generation in listOf("interrupted", "failed")) Action("重试", { state.changeDraft("retry") }, !state.busy && state.keyConfigured)
                if (review == "draft") {
                    Action("丢弃草案", { state.changeDraft("discard") }, !state.busy)
                    Action("应用 ${accepted.size} 项变更", { confirming = true }, accepted.isNotEmpty() && !state.busy)
                }
            }
        }
        if (review != "discarded") items.forEach { item ->
            val itemId = item.string("id").orEmpty()
            val proposed = (item["proposed_changes"] as? JsonObject) ?: JsonObject(emptyMap())
            val chosen = decisions[itemId]
            val changes = (chosen?.get("changes") as? JsonObject)
                ?: (item["reviewed_changes"] as? JsonObject)
                ?: proposed
            val original = state.data.tasks.firstOrNull { it.id == item.string("target_task_id") }
            GlassSurface(Modifier.fillMaxWidth()) {
                SectionTitle(operationName(item.string("operation")), original?.title ?: changes.string("title").orEmpty())
                if (original != null && review == "draft") {
                    val dates = listOfNotNull(original.start.takeIf { it.isNotBlank() }, original.due.takeIf { it.isNotBlank() })
                    SmallLabel("当前：${dates.joinToString(" 至 ").ifBlank { "无日期" }} · ${original.estimated?.let { "$it 分钟" } ?: "默认估算"}")
                }
                ChangeFields(changes)
                if (review == "draft") {
                    val decision = chosen?.string("decision")
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Action("接受", { decide(itemId, "accept") }, decision != "accept")
                        Action("拒绝", { decide(itemId, "reject") }, decision != "reject")
                        if (item.string("operation") != "cancel") Action("修改后接受") { editing = item }
                    }
                    if (decision == "modified_accept") SmallLabel("已修改，等待应用", Mint)
                } else item.string("review_decision")?.let { decision ->
                    SmallLabel(if (decision == "reject") "已拒绝" else "已应用")
                }
            }
        }
    }

    editing?.let { item ->
        val itemId = item.string("id").orEmpty()
        val changes = (decisions[itemId]?.get("changes") as? JsonObject)
            ?: (item["proposed_changes"] as? JsonObject) ?: JsonObject(emptyMap())
        EditPlanItem(item.string("operation").orEmpty(), changes, { editing = null }) {
            decide(itemId, "modified_accept", it)
            editing = null
        }
    }

    if (confirming) {
        val parentIds = items.mapNotNull { item ->
            val decision = accepted[item.string("id")] ?: return@mapNotNull null
            val changes = (decision["changes"] ?: item["proposed_changes"]) as? JsonObject
            changes?.string("parent_task_id")
        }.toSet()
        val parents = state.data.tasks.filter { it.id in parentIds && !it.isParent && (it.manualProgress ?: 0) > 0 }
        GlassDialog(onDismissRequest = { confirming = false }, title = { Text("应用 ${accepted.size} 项变更？") },
            text = { Column {
                Text("应用后会更新正式任务。未接受的建议不参与本次应用。")
                if (parents.isNotEmpty()) Text("以下任务将改由子任务汇总进度：${parents.joinToString { it.title }}")
            } },
            confirmButton = { Action("确认应用", {
                state.applyDraft(decisions.toMap(), parents.associate { it.id to it.revision })
                confirming = false
            }, !state.busy) },
            dismissButton = { Action("返回") { confirming = false } })
    }
}

@Composable private fun ChangeFields(changes: JsonObject) {
    val labels = mapOf("title" to "标题", "description" to "说明", "priority" to "优先级",
        "start_date" to "开始日期", "due_date" to "截止日期", "estimated_minutes" to "预计分钟数")
    changes.forEach { (field, value) ->
        val label = labels[field] ?: return@forEach
        val display = (value as? JsonPrimitive)?.contentOrNull
        val translated = if (field == "priority") Priority.entries.firstOrNull { it.apiValue == display }?.label else display
        Text("$label · ${translated ?: "清空"}", color = Ink)
    }
}

@Composable private fun EditPlanItem(operation: String, changes: JsonObject, onClose: () -> Unit, save: (JsonObject) -> Unit) {
    val fields = remember { mutableStateMapOf<String, String>().apply {
        changes.forEach { (key, value) -> put(key, (value as? JsonPrimitive)?.contentOrNull.orEmpty()) }
    } }
    val hasText = operation == "create" || operation == "update"
    val hasDates = operation == "create" || operation == "reschedule"
    var error by remember { mutableStateOf<String?>(null) }
    val labels = linkedMapOf(
        "title" to "标题", "description" to "说明", "estimated_minutes" to "预计分钟数",
        "start_date" to "开始日期 YYYY-MM-DD", "due_date" to "截止日期 YYYY-MM-DD",
    ).filterKeys { field -> if (field in listOf("start_date", "due_date")) hasDates else hasText }
    GlassDialog(onDismissRequest = onClose, title = { Text("修改后接受") },
        text = { Column(Modifier.heightIn(max = 420.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            labels.forEach { (field, label) ->
                OutlinedTextField(fields[field].orEmpty(), { fields[field] = it }, label = { Text(label) }, singleLine = field != "description")
            }
            error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        } },
        confirmButton = { Action("保存并接受") {
            val submitted = labels.keys.filter { it in fields }
            val title = fields["title"].orEmpty().trim()
            val minutes = fields["estimated_minutes"].orEmpty().trim()
            val elapsed = minutes.toLongOrNull()
            error = when {
                (operation == "create" || "title" in submitted) && title.isBlank() -> "请输入标题"
                minutes.isNotBlank() && (elapsed == null || elapsed < 1) -> "请输入有效分钟数"
                listOf("start_date", "due_date").any { !fields[it].isNullOrBlank() && !validDate(fields.getValue(it).trim()) } -> "请输入有效日期"
                else -> null
            }
            if (error == null) save(buildJsonObject {
                changes.forEach { (key, value) -> put(key, value) }
                submitted.forEach { key ->
                    if (key == "estimated_minutes") put(key, elapsed)
                    else put(key, fields[key]?.trim()?.takeIf { it.isNotEmpty() })
                }
            })
        } },
        dismissButton = { Action("返回", onClose) })
}
