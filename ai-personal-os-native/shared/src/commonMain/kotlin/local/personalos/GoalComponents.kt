package local.personalos

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable fun GoalProgress(state:AppState,goal:Goal) {
    val progress = ((goal.percent ?: 0f) / 100f).coerceIn(0f,1f)
    Column(Modifier.fillMaxWidth().clickable{state.page=1;state.selectedGoalId=goal.id}) {
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){Text(goal.title,color=Ink,fontSize=14.sp);Text(goal.percent?.let { "${it.toInt()}%" } ?: "—",color=Color(goal.color),fontSize=13.sp)}
        Spacer(Modifier.height(10.dp))
        LinearProgressIndicator(progress={progress},modifier=Modifier.fillMaxWidth().height(4.dp),color=Color(goal.color),trackColor=Color.White.copy(alpha=.09f))
        Spacer(Modifier.height(8.dp))
        SmallLabel("${goal.completed} / ${goal.leafCount} 项完成 · ${goal.due.ifBlank { "无截止日期" }}")
    }
}

@Composable fun GoalCard(state:AppState,goal:Goal,modifier:Modifier=Modifier) {
    GlassSurface(modifier) {
        SmallLabel(when(goal.status) { "completed" -> "已完成"; "canceled" -> "已取消"; else -> "进行中" },Color(goal.color))
        Spacer(Modifier.height(14.dp))
        Text(goal.title,color=Color(goal.color),fontSize=24.sp)
        Spacer(Modifier.height(12.dp))
        Text(goal.description,color=Muted,fontSize=13.sp)
        Spacer(Modifier.height(28.dp))
        GoalProgress(state,goal)
        Spacer(Modifier.height(16.dp))
        Action("查看目标详情"){state.selectedGoalId=goal.id}
    }
}

@Composable fun GoalsPage(state:AppState,compact:Boolean) {
    var creating by remember { mutableStateOf(false) }
    var editing by remember { mutableStateOf<Goal?>(null) }
    var closing by remember { mutableStateOf<Pair<Goal, String>?>(null) }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(18.dp)) {
        Action("＋ 新目标", { creating = true }, !state.busy)
        if(state.data.goals.isEmpty()) EmptyState("还没有目标。创建目标后可以添加关联任务。")
        val perRow = if (compact) 1 else 3
        state.data.goals.chunked(perRow).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(18.dp)) {
                row.forEach { GoalCard(state, it, Modifier.weight(1f)) }
                repeat(perRow - row.size) { Spacer(Modifier.weight(1f)) }
            }
        }
        val goal=state.data.goals.find{it.id==state.selectedGoalId} ?: state.data.goals.firstOrNull()
        if(goal!=null) GlassSurface(Modifier.fillMaxWidth()) {
            SectionTitle(goal.title,goal.due.ifBlank { "无截止日期" })
            Text(goal.description,color=Muted,fontSize=14.sp)
            if (goal.criteria.isNotBlank()) Text("验收标准 · ${goal.criteria}", color = Muted)
            Spacer(Modifier.height(18.dp))
            val tasks=state.data.tasks.filter{it.goalId==goal.id}
            if(tasks.isEmpty())EmptyState("这个目标还没有关联任务") else tasks.forEach{TaskRow(state,it)}
            if (goal.status == "active") {
                Row {
                    Action("创建关联任务", {state.createGoalId=goal.id;state.showCreate=true}, !state.busy)
                    Action("编辑目标", { editing = goal }, !state.busy)
                }
                Row {
                    Action("完成目标",{ closing = goal to "complete" }, !state.busy)
                    Action("取消目标",{ closing = goal to "cancel" }, !state.busy)
                }
            }
        }
    }
    if (creating || editing != null) GoalEditor(state, editing) { creating = false; editing = null }
    closing?.let { (goal, action) ->
        GlassDialog(onDismissRequest={closing=null}, title={Text(if(action=="complete")"完成目标？" else "取消目标？")},
            text={Text(goal.title)}, confirmButton={Action("确认", {state.closeGoal(goal,action);closing=null}, !state.busy)},
            dismissButton={Action("返回"){closing=null}})
    }
}

@Composable private fun GoalEditor(state: AppState, goal: Goal?, onClose: () -> Unit) {
    var title by remember { mutableStateOf(goal?.title.orEmpty()) }
    var description by remember { mutableStateOf(goal?.description.orEmpty()) }
    var criteria by remember { mutableStateOf(goal?.criteria.orEmpty()) }
    var due by remember { mutableStateOf(goal?.due.orEmpty()) }
    GlassDialog(onDismissRequest=onClose, title={Text(if (goal == null) "新建目标" else "编辑目标")},
        text={
            Column(Modifier.heightIn(max=480.dp).verticalScroll(rememberScrollState()), verticalArrangement=Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(title,{title=it},label={Text("名称")},singleLine=true)
                OutlinedTextField(due,{due=it},label={Text("截止日期 YYYY-MM-DD")},singleLine=true)
                OutlinedTextField(description,{description=it},label={Text("描述")})
                OutlinedTextField(criteria,{criteria=it},label={Text("验收标准")})
            }
        },
        confirmButton={Action("保存", {state.saveGoal(goal,title,description,due,criteria,onClose)}, !state.busy && title.isNotBlank() && (due.isBlank() || validDate(due.trim())))},
        dismissButton={Action("返回",onClose)})
}

@Composable fun DetailField(label:String,value:String,color:Color=Ink) {
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) { Text(label,color=Muted,fontSize=13.sp);Text(value,color=color,fontSize=13.sp) }
}
