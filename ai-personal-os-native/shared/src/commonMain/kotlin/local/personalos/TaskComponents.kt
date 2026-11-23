package local.personalos

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

fun statusColor(status:Status):Color=when(status) { Status.DOING->Gold;Status.DONE->Mint;Status.BLOCKED->Color(0xFFF0B3A8);else->Muted }

@Composable fun TaskRow(state:AppState,task:Task,compact:Boolean=false) {
    Row(Modifier.fillMaxWidth().clickable {state.selectedTaskId=task.id}.padding(vertical=13.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(12.dp)) {
        Text(if(task.status==Status.DONE)"✓" else if(task.status==Status.DOING)"◐" else if(task.status==Status.BLOCKED)"!" else "○",Modifier.clickable { if(task.status!=Status.DONE&&task.status!=Status.CANCELLED)state.completeId=task.id },color=statusColor(task.status),fontSize=20.sp)
        Column(Modifier.weight(1f)) {
            Text((if(task.parentId!=null)"↳ " else "")+task.title,color=if(task.status==Status.DONE)Muted else Ink,fontSize=14.sp,maxLines=2,overflow=TextOverflow.Ellipsis)
            Spacer(Modifier.height(5.dp))
            Text("${state.goalName(task.goalId)} · ${task.status.label}",fontSize=11.sp,color=Muted,maxLines=1,overflow=TextOverflow.Ellipsis)
        }
        Column(horizontalAlignment=Alignment.End) {
            Text(if(task.due<state.today&&task.status !in listOf(Status.DONE,Status.CANCELLED))"已逾期" else if(task.due==state.today)"今天" else task.due.drop(5),color=if(task.due<state.today&&task.status !in listOf(Status.DONE,Status.CANCELLED))Color(0xFFEAB3A3) else Muted,fontSize=11.sp)
            Text("${task.minutes} 分钟",color=Muted,fontSize=11.sp)
            if(!compact)Text(task.priority.label,color=if(task.priority==Priority.HIGH)Gold else Muted,fontSize=10.sp)
        }
    }
    HorizontalDivider(color=Color.White.copy(alpha=.07f))
}

@Composable fun TaskList(state:AppState,tasks:List<Task>,modifier:Modifier=Modifier) {
    if(tasks.isEmpty())EmptyState("没有符合条件的任务")
    else LazyColumn(modifier) {items(tasks,key={it.id}) {TaskRow(state,it)} }
}

@Composable fun TasksPage(state:AppState) {
    var status by remember{mutableStateOf<Status?>(null)}
    var priority by remember{mutableStateOf<Priority?>(null)}
    var goal by remember{mutableStateOf<String?>(null)}
    var query by remember{mutableStateOf("")}
    GlassSurface(Modifier.fillMaxSize()) {
        SectionTitle("所有任务","${state.data.tasks.count{it.status!=Status.DONE&&it.status!=Status.CANCELLED}} 项待推进",{Action("＋ 新建任务"){state.showCreate=true}})
        OutlinedTextField(query,{query=it},Modifier.fillMaxWidth(),placeholder={Text("搜索任务标题")},singleLine=true)
        Spacer(Modifier.height(10.dp))
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(8.dp)) {
            Picker("状态",status?.label ?: "全部",Status.entries.map{it.label}, { index -> status=if(index==null)null else Status.entries[index] },Modifier.weight(1f))
            Picker("优先级",priority?.label ?: "全部",Priority.entries.map{it.label},{ index -> priority=if(index==null)null else Priority.entries[index] },Modifier.weight(1f))
            Picker("目标",goal?.let{state.goalName(it)} ?: "全部",state.data.goals.map{it.title},{ index -> goal=index?.let{state.data.goals[it].id} },Modifier.weight(1f))
        }
        val matches=state.data.tasks.filter{(status==null||it.status==status)&&(priority==null||it.priority==priority)&&(goal==null||it.goalId==goal)&&it.title.contains(query,true)}
        val ordered=matches.sortedWith(compareBy<Task>{it.due}.thenBy{it.parentId ?: it.id}.thenBy{it.parentId!=null})
        SmallLabel("${ordered.size} 项 · 点击任务查看详情")
        TaskList(state,ordered,Modifier.weight(1f))
    }
}

@Composable fun Picker(label:String,value:String,options:List<String>,onSelect:(Int?)->Unit,modifier:Modifier=Modifier,allowAll:Boolean=true) {
    var expanded by remember{mutableStateOf(false)}
    Box(modifier) {
        TextButton(onClick={expanded=true},modifier=Modifier.fillMaxWidth()) { Text("$label · $value ▾",maxLines=1,overflow=TextOverflow.Ellipsis,fontSize=11.sp) }
        DropdownMenu(expanded=expanded,onDismissRequest={expanded=false}) {
            if(allowAll)DropdownMenuItem(text={Text("全部")},onClick={onSelect(null);expanded=false})
            options.forEachIndexed { index,text -> DropdownMenuItem(text={Text(text)},onClick={onSelect(index);expanded=false}) }
        }
    }
}

@Composable fun TaskDetailDrawer(state:AppState,id:String,compact:Boolean) {
    val task=state.data.tasks.find{it.id==id} ?: return
    var editing by remember(id){mutableStateOf(false)}
    var command by remember(id) { mutableStateOf("") }
    var reason by remember(id) { mutableStateOf("") }
    Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha=.32f))) {
        Box(Modifier.fillMaxSize().clickable {state.selectedTaskId=null})
        GlassSurface(Modifier.align(Alignment.CenterEnd).fillMaxHeight().width(if(compact)360.dp else 440.dp).padding(8.dp)) {
            Column(Modifier.verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(18.dp)) {
                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {SmallLabel("任务详情");Action("关闭"){state.selectedTaskId=null}}
                Text(task.title,fontSize=23.sp,color=Ink)
                SmallLabel(state.goalName(task.goalId),Lilac)
                DetailField("状态",task.status.label,statusColor(task.status))
                DetailField("优先级",task.priority.label)
                DetailField("开始日期",task.start.ifBlank { "未排期" })
                DetailField("截止日期",task.due.ifBlank { "未设置" })
                DetailField("预计耗时",task.estimated?.let { "$it 分钟" } ?: if (task.isParent) "由子任务汇总" else "默认 ${task.minutes} 分钟")
                if (task.blockedReason.isNotBlank()) Text("阻塞原因 · ${task.blockedReason}", color = Gold)
                task.parentId?.let{ parent -> Action("父任务 · ${state.data.tasks.find{it.id==parent}?.title ?: parent}"){state.selectedTaskId=parent} }
                Text(task.notes.ifBlank{"暂无补充说明"},color=Muted,fontSize=14.sp)
                val children=state.data.tasks.filter{it.parentId==id}
                if(children.isNotEmpty()) {SectionTitle("子任务","最多两级");children.forEach{TaskRow(state,it,true)}}
                val open = !state.busy && state.data.goals.any { it.id == task.goalId && it.status == "active" }
                val active = task.status !in listOf(Status.DONE, Status.CANCELLED)
                Row {
                    Action("编辑任务", { editing = true }, open && active)
                    Action("完成任务", { state.completeId = id }, open && active)
                    if (active && task.status != Status.DOING) Action(if (task.status == Status.TODO) "开始" else "恢复",{ state.changeTaskStatus(task, Status.DOING) },open)
                }
                Row {
                    if (active && task.status != Status.BLOCKED) Action("标记阻塞", { command = "阻塞任务" }, open)
                    if (active) Action("取消任务", { command = "取消任务" }, open)
                    Action("删除任务", { command = "删除任务" }, open && children.isEmpty() && !task.isParent)
                }
            }
        }
    }
    if(editing)TaskEditor(state,task){editing=false}
    if (command.isNotEmpty()) GlassDialog(
        onDismissRequest = { command = "" },
        title = { Text(command) },
        text = {
            if (command == "阻塞任务") OutlinedTextField(reason, { reason = it }, label = { Text("阻塞原因") })
            else Text(task.title)
        },
        confirmButton = { Action("确认", {
            when (command) {
                "删除任务" -> state.deleteTask(task)
                "取消任务" -> state.changeTaskStatus(task, Status.CANCELLED)
                else -> state.changeTaskStatus(task, Status.BLOCKED, reason)
            }
            command = ""
        }, !state.busy && (command != "阻塞任务" || reason.isNotBlank())) },
        dismissButton = { Action("返回") { command = "" } },
    )
}

@Composable fun TaskEditor(state: AppState, task: Task?, onClose: () -> Unit) {
    val goals = state.data.goals.filter { it.status == "active" }
    var goal by remember { mutableStateOf(task?.goalId ?: state.createGoalId ?: goals.firstOrNull()?.id.orEmpty()) }
    var title by remember { mutableStateOf(task?.title.orEmpty()) }
    var notes by remember { mutableStateOf(task?.notes.orEmpty()) }
    var start by remember { mutableStateOf(task?.start.orEmpty()) }
    var due by remember { mutableStateOf(task?.due.orEmpty()) }
    var minutes by remember { mutableStateOf(task?.estimated?.toString().orEmpty()) }
    var priority by remember { mutableStateOf(task?.priority?.takeIf { task.priorityMode == "manual" }) }
    var parentId by remember { mutableStateOf<String?>(null) }
    var confirmed by remember(parentId) { mutableStateOf(false) }
    val parents = state.data.tasks.filter { it.parentId == null && it.goalId == goal && it.status !in listOf(Status.DONE, Status.CANCELLED) }
    val parent = parents.firstOrNull { it.id == parentId }
    val needsConfirmation = parent != null && !parent.isParent && (parent.manualProgress ?: 0) > 0
    var error by remember { mutableStateOf<String?>(null) }

    GlassDialog(
        onDismissRequest = onClose,
        title = { Text(if (task == null) "新建任务" else "编辑任务") },
        text = {
            Column(Modifier.heightIn(max = 480.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(title, { title = it }, label = { Text("任务标题") }, singleLine = true)
                if (task == null) {
                    Picker("所属目标", state.goalName(goal), goals.map { it.title }, { index ->
                        index?.let { goal = goals[it].id; parentId = null }
                    }, allowAll = false)
                    Picker("父任务", parent?.title ?: "无", listOf("无") + parents.map { it.title }, { index ->
                        parentId = index?.takeIf { it > 0 }?.let { parents[it - 1].id }
                    }, allowAll = false)
                    if (needsConfirmation) Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(confirmed, { confirmed = it })
                        Text("确认改由子任务汇总父任务进度")
                    }
                }
                Picker("优先级", priority?.label ?: "自动", listOf("自动") + Priority.entries.map { it.label }, { index ->
                    priority = index?.takeIf { it > 0 }?.let { Priority.entries[it - 1] }
                }, allowAll = false)
                OutlinedTextField(start, { start = it }, label = { Text("开始日期 YYYY-MM-DD") }, singleLine = true)
                OutlinedTextField(due, { due = it }, label = { Text("截止日期 YYYY-MM-DD") }, singleLine = true)
                OutlinedTextField(minutes, { minutes = it }, label = { Text("预计分钟数，可留空") }, singleLine = true)
                OutlinedTextField(notes, { notes = it }, label = { Text("补充说明") }, minLines = 2)
                error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            }
        },
        confirmButton = {
            Action("保存", {
                val estimate = minutes.trim().toLongOrNull()
                error = when {
                    goal.isBlank() -> "请先创建并选择一个目标"
                    title.isBlank() -> "请填写任务标题"
                    listOf(start, due).any { it.isNotBlank() && !validDate(it.trim()) } -> "请输入有效日期"
                    minutes.isNotBlank() && (estimate == null || estimate <= 0) -> "预计耗时须为正整数"
                    else -> null
                }
                if (error == null) state.saveTask(task, goal, title, notes, start, due, estimate, priority, parent, confirmed, onClose)
            }, !state.busy && (!needsConfirmation || confirmed))
        },
        dismissButton = { Action("返回", onClose) },
    )
}
