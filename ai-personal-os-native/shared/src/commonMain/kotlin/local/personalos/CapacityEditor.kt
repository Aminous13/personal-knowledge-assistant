package local.personalos

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable internal fun CapacityEditor(state: AppState, onClose: () -> Unit) {
    val weekdays = listOf("周一", "周二", "周三", "周四", "周五", "周六", "周日")
    val settings = state.capacitySettings
    var weekday by remember { mutableIntStateOf(dayOfWeek(state.today)) }
    val rule = settings?.rules?.firstOrNull { it.weekday == weekday }
    var weeklyMinutes by remember(weekday, rule) { mutableStateOf(rule?.minutes?.toString().orEmpty()) }
    var enabled by remember(weekday, rule) { mutableStateOf(rule?.enabled ?: true) }
    var date by remember { mutableStateOf(state.today) }
    val exception = settings?.exceptions?.firstOrNull { it.date == date.trim() }
    var exceptionMinutes by remember(date, exception) { mutableStateOf(exception?.minutes?.toString().orEmpty()) }
    var note by remember(date, exception) { mutableStateOf(exception?.note.orEmpty()) }
    val canWrite = settings != null && !state.busy
    val minutes = weeklyMinutes.trim().toIntOrNull()
    val oneOff = exceptionMinutes.trim().toIntOrNull()

    GlassDialog(onDismissRequest = onClose, title = { Text("容量设置") }, text = {
        Column(Modifier.heightIn(max = 460.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (settings == null) {
                Action("读取容量设置", state::loadCapacitySettings, !state.busy)
            } else {
                SmallLabel("每周规则")
                Picker("星期", weekdays[weekday - 1], weekdays, { index -> index?.let { weekday = it + 1 } }, allowAll = false)
                OutlinedTextField(weeklyMinutes, { weeklyMinutes = it }, label = { Text("可用分钟数（0–1440）") }, singleLine = true)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(checked = enabled, onCheckedChange = { enabled = it })
                    Text("启用此星期的规则")
                }
                Row {
                    Action("保存此星期", { state.setWeeklyRule(weekday, minutes, enabled) }, canWrite && minutes in 0..1440)
                    if (rule != null) Action("移除此规则", { state.setWeeklyRule(weekday, null, false) }, canWrite)
                }
                HorizontalDivider()
                SmallLabel("日期例外")
                if (settings.exceptions.isNotEmpty()) {
                    val dates = settings.exceptions.map { it.date }
                    Picker("已有例外", exception?.date ?: "选择日期", dates, { index -> index?.let { date = dates[it] } }, allowAll = false)
                }
                OutlinedTextField(date, { date = it }, label = { Text("日期 YYYY-MM-DD") }, singleLine = true)
                OutlinedTextField(exceptionMinutes, { exceptionMinutes = it }, label = { Text("当天可用分钟数（0–1440）") }, singleLine = true)
                OutlinedTextField(note, { note = it }, label = { Text("备注（可选）") }, singleLine = true)
                Row {
                    Action("保存日期例外", { state.setCapacityException(date.trim(), oneOff, note) },
                        canWrite && validDate(date.trim()) && oneOff in 0..1440)
                    if (exception != null) Action("移除例外", { state.setCapacityException(exception.date, null, "") }, canWrite)
                }
                Action("重新读取容量设置", state::loadCapacitySettings, !state.busy)
            }
        }
    }, confirmButton = { Action("完成", onClose) })
}
