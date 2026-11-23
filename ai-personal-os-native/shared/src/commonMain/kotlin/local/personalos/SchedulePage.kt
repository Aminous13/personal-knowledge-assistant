package local.personalos

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable fun SchedulePage(state:AppState,compact:Boolean) {
    Column(Modifier.fillMaxSize(),verticalArrangement=Arrangement.spacedBy(16.dp)) {
        Text("未来 7 天 · 按可用容量排期",color=Muted,fontSize=13.sp)
        Row(Modifier.weight(1f).horizontalScroll(rememberScrollState()),horizontalArrangement=Arrangement.spacedBy(12.dp)) {
            (0..6).forEach {offset ->
                val date=shiftDay(state.today,offset)
                val capacity = state.capacities[date] ?: CapacityDay(0, 0, emptySet())
                val tasks = state.data.tasks.filter { it.id in capacity.taskIds }
                val load = capacity.allocated
                GlassSurface(Modifier.width(if(compact)280.dp else 238.dp).fillMaxHeight()) {
                    Text(if(offset==0)"今天" else "周${listOf("一","二","三","四","五","六","日")[dayOfWeek(date)-1]}",color=if(offset==0)Gold else Ink,fontSize=21.sp)
                    SmallLabel(date)
                    Spacer(Modifier.height(20.dp))
                    Text("$load / ${capacity.available} 分钟",color=Mint,fontSize=14.sp)
                    Spacer(Modifier.height(8.dp))
                    LinearProgressIndicator(progress={(load.toFloat()/capacity.available.coerceAtLeast(1)).coerceIn(0f,1f)},modifier=Modifier.fillMaxWidth().height(4.dp),color=Mint,trackColor=Color.White.copy(alpha=.1f))
                    Spacer(Modifier.height(22.dp))
                    Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {if(tasks.isEmpty())EmptyState("暂无安排") else tasks.forEach{TaskRow(state,it,true)}}
                }
            }
        }
        if (state.gapCount > 0) SmallLabel("${state.gapCount} 项任务存在容量缺口。点击任务可编辑日期。", Gold)
    }
}
