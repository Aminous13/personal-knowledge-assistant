package local.personalos

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable fun Dashboard(state:AppState,compact:Boolean) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(18.dp)) {
        GreetingBanner(state)
        val tasks=state.data.tasks
        val active=tasks.filter{it.status !in listOf(Status.DONE,Status.CANCELLED)}
        Row(horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            OverviewStat("今日待办",active.count{it.due==state.today || it.id in state.capacities[state.today]?.taskIds.orEmpty()},Gold,Modifier.weight(1f))
            OverviewStat("今日完成",tasks.count{it.completedDate==state.today},Mint,Modifier.weight(1f))
            OverviewStat("临近截止",active.count{it.due in state.today..shiftDay(state.today,2)},Lilac,Modifier.weight(1f))
        }
        val alerts=buildList {
            val late=active.count{it.due.isNotEmpty() && it.due<state.today};if(late>0)add("$late 项任务已逾期")
            val blocked=active.count{it.status==Status.BLOCKED};if(blocked>0)add("$blocked 项等待解除阻塞")
            if(state.gapCount>0)add("${state.gapCount} 项任务存在容量缺口")
        }
        if(alerts.isNotEmpty())GlassSurface(Modifier.fillMaxWidth()) {Text(alerts.joinToString(" · "),color=Gold,fontSize=12.sp);Action("查看时间安排"){state.page=4}}
        if (state.reminders.isNotEmpty()) GlassSurface(Modifier.fillMaxWidth()) {
            SectionTitle("截止提醒")
            state.reminders.forEach { reminder ->
                Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    Text("${reminder.string("title")} · ${reminder.string("due_date")}", Modifier.weight(1f))
                    Action("已知晓", { reminder.string("id")?.let(state::acknowledgeReminder) }, !state.busy)
                }
            }
        }
        if(compact) {
            TodayTaskList(state)
            AIPlannerCard(state)
        } else Row(horizontalArrangement=Arrangement.spacedBy(18.dp)) {
            TodayTaskList(state,Modifier.weight(1f))
            AIPlannerCard(state,Modifier.width(292.dp))
        }
        if(compact) {
            GoalProgressCard(state)
            UpcomingTimeline(state)
        } else Row(horizontalArrangement=Arrangement.spacedBy(18.dp)) {
            GoalProgressCard(state,Modifier.weight(1f))
            UpcomingTimeline(state,Modifier.weight(1f))
        }
    }
}

@Composable fun GreetingBanner(state:AppState) {
    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
        Column(Modifier.weight(1f)) {
            Text(when(localHour()){in 0..11->"早上好";in 12..17->"下午好";else->"晚上好"},color=Ink,fontSize=28.sp)
            Spacer(Modifier.height(8.dp))
            Text(greetings[state.data.greetingIndex.coerceIn(greetings.indices)],color=Muted,fontSize=14.sp)
        }
        Action("换一句"){state.changeGreeting()}
    }
}

@Composable private fun OverviewStat(label:String,count:Int,color:Color,modifier:Modifier) {
    GlassSurface(modifier) {
        Text(label,color=Muted,fontSize=12.sp)
        Spacer(Modifier.height(8.dp))
        Text(count.toString(),color=color,fontSize=32.sp)
    }
}

@Composable fun TodayTaskList(state:AppState,modifier:Modifier=Modifier) {
    GlassSurface(modifier.fillMaxWidth()) {
        SectionTitle("今日任务","先处理最重要的下一步",action={Action("全部任务"){state.page=2}})
        val todayTasks=state.data.tasks.filter {
            (it.due.isNotEmpty() && it.due <= state.today || it.id in state.capacities[state.today]?.taskIds.orEmpty()) &&
                it.status !in listOf(Status.CANCELLED, Status.DONE)
        }.sortedWith(compareBy<Task>{it.due}.thenBy{it.priority.ordinal}).take(7)
        if(todayTasks.isEmpty())EmptyState("今天没有待办，可以为自己留点空闲。") else todayTasks.forEach{TaskRow(state,it)}
        Action("＋ 添加任务", {
            if (state.data.goals.any { it.status == "active" }) state.showCreate = true
            else { state.page = 1; state.notice = "请先创建一个进行中的目标" }
        }, !state.busy)
    }
}

@Composable fun GoalProgressCard(state:AppState,modifier:Modifier=Modifier) {
    GlassSurface(modifier.fillMaxWidth()) {
        SectionTitle("目标进度",action={Action("查看目标"){state.page=1}})
        state.data.goals.take(3).forEach {goal -> GoalProgress(state,goal);Spacer(Modifier.height(20.dp))}
    }
}

@Composable fun UpcomingTimeline(state:AppState,modifier:Modifier=Modifier) {
    GlassSurface(modifier.fillMaxWidth()) {
        SectionTitle("近期安排","未来 7 天")
        (0..6).forEach {offset ->
            val date=shiftDay(state.today,offset)
            val capacity = state.capacities[date]
            val tasks=state.data.tasks.filter{it.id in capacity?.taskIds.orEmpty()}
            Row(Modifier.fillMaxWidth().padding(vertical=7.dp),horizontalArrangement=Arrangement.spacedBy(16.dp)) {
                Text(if(offset==0)"今天" else date.drop(5),Modifier.width(44.dp),color=if(offset==0)Gold else Muted,fontSize=12.sp)
                Column(Modifier.weight(1f)) {Text(tasks.firstOrNull()?.title ?: "暂无安排",color=if(tasks.isEmpty())Muted else Ink,fontSize=12.sp,maxLines=1);if(tasks.size>1)SmallLabel("另有 ${tasks.size-1} 项 · ${capacity?.allocated ?: 0} 分钟")}
            }
        }
    }
}

@Composable fun AIPlannerCard(state:AppState,modifier:Modifier=Modifier) {
    GlassSurface(modifier.fillMaxWidth()) {
        SectionTitle("AI 规划助手","百炼")
        val draft = state.draft
        Text(when {
            !state.keyConfigured -> "百炼 API Key 待配置"
            draft?.string("generation_status") in listOf("pending", "running") -> "正在生成草案"
            draft?.string("review_status") == "draft" -> "${draft.objects("items").size} 项建议待审核"
            else -> "可以按目标生成规划草案"
        },color=Ink,fontSize=15.sp)
        Spacer(Modifier.height(22.dp))
        Button(onClick={state.page=3},modifier=Modifier.fillMaxWidth()){Text("打开 AI 规划")}
        Spacer(Modifier.height(10.dp))
        Text("建议通过确认后才会改变正式任务。",color=Muted,fontSize=11.sp)
    }
}
