package local.personalos

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.*
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.haooz.softglass.*
import com.haooz.softglass.backdrop.backdrops.*
import com.haooz.softglass.platform.isRuntimeShaderEffectSupported
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first

private val pageNames=listOf("今日概览","目标","任务","AI 规划","时间规划")

@Composable
fun PersonalOS(
    transport: BackendTransport,
    foreground: Boolean = true,
    dataSettings: (@Composable () -> Unit)? = null,
    refreshVersion: Int = 0,
) {
    val scope = rememberCoroutineScope()
    val state = remember(transport, scope) { AppState(transport, scope) }
    var lastRestore by remember(state) { mutableIntStateOf(refreshVersion) }
    LaunchedEffect(state, foreground, refreshVersion) {
        if (!foreground) return@LaunchedEffect
        snapshotFlow { state.busy }.first { !it }
        if (lastRestore != refreshVersion) {
            state.clearAfterRestore()
            lastRestore = refreshVersion
        }
        state.refresh()
        while (true) {
            delay(20_000)
            if (state.dayChanged() && !state.busy) state.refresh()
        }
    }
    val planningGoal = state.planningGoalId
    LaunchedEffect(state, planningGoal, state.page, foreground) {
        if (foreground && planningGoal.isNotEmpty() && (state.page == 3 || !state.planningLoaded)) {
            snapshotFlow { state.busy }.first { !it }
            state.loadPlanningGoal(planningGoal)
        }
    }
    val currentDraft = state.draft
    val generation = currentDraft?.string("generation_status")
    LaunchedEffect(state, currentDraft?.string("id"), generation, foreground) {
        if (foreground && generation in listOf("pending", "running")) while (true) {
            delay(1_200)
            state.pollDraft()
        }
    }
    var wallpaper by remember { mutableIntStateOf(0) }
    val backdrop=rememberLayerBackdrop()
    MaterialTheme(colorScheme=darkColorScheme(primary=Gold,onPrimary=Color(0xFF29281F),surface=Color(0xFF2F303B),onSurface=Ink,onSurfaceVariant=Muted,outline=Color(0xFF66636F),secondary=Mint,error=Color(0xFFF1B4AF))) {
        SoftGlassTheme(preset=OriginalMaterial.spec,level=OriginalMaterial.level,isDark=true) {
            CompositionLocalProvider(LocalBackdrop provides backdrop,LocalContentColor provides Ink,LocalFrostBlur provides state.data.glassBlurDp) {
                BoxWithConstraints(Modifier.fillMaxSize().onPreviewKeyEvent {
                    if(it.type==KeyEventType.KeyDown && it.isCtrlPressed && it.key==Key.K) { state.showSearch=true; true }
                    else if(it.type==KeyEventType.KeyDown && it.key==Key.Escape) { state.selectedTaskId=null;state.showSearch=false;true } else false
                }) {
                    val compact=maxWidth<800.dp
                    Wallpaper(Modifier.fillMaxSize().layerBackdrop(backdrop),wallpaper)
                    Column(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing).padding(if(compact)12.dp else 20.dp)) {
                        Row(Modifier.weight(1f),horizontalArrangement=Arrangement.spacedBy(20.dp)) {
                            if(!compact) AppSidebar(state)
                            Column(Modifier.weight(1f),verticalArrangement=Arrangement.spacedBy(16.dp)) {
                                AppHeader(state,compact)
                                if(state.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
                                state.error?.let { error -> GlassSurface(Modifier.fillMaxWidth()) { Text(error,color=Gold); Action("重试", state::refresh, !state.busy) } }
                                if(!isRuntimeShaderEffectSupported()) Text("此设备不支持原版实时着色器，当前为兼容显示。",color=Gold,fontSize=12.sp)
                                Box(Modifier.weight(1f).fillMaxWidth()) {
                                    if (state.loaded) when(state.page) {
                                        0 -> Dashboard(state,compact)
                                        1 -> GoalsPage(state,compact)
                                        2 -> TasksPage(state)
                                        3 -> PlanningProposalReview(state)
                                        4 -> SchedulePage(state,compact)
                                    }
                                }
                            }
                        }
                        if(compact) {
                            Spacer(Modifier.height(10.dp))
                            GlassSurface(Modifier.fillMaxWidth()) {
                                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceEvenly) {
                                    pageNames.forEachIndexed { index,name -> Column(Modifier.clickable { state.page=index }.padding(2.dp),horizontalAlignment=Alignment.CenterHorizontally) {
                                        LucideIcon(index,if(state.page==index)Gold else Muted)
                                        Text(name.replace("今日概览","概览").replace("时间规划","时间"),color=if(state.page==index)Gold else Muted,fontSize=10.sp)
                                    } }
                                }
                            }
                        }
                    }
                    state.selectedTaskId?.let { id -> TaskDetailDrawer(state,id,compact) }
                    if(state.showCreate) TaskEditor(state,null) {state.showCreate=false;state.createGoalId=null}
                    if(state.showSearch) SearchPanel(state)
                    state.completeId?.let { id ->
                        val task=state.data.tasks.find{it.id==id}
                        GlassDialog(onDismissRequest={state.completeId=null},title={Text("完成这项任务？")},text={Text(task?.title ?: "任务不存在")},confirmButton={Action("确认完成",state::completeTask,task!=null && !state.busy)},dismissButton={Action("返回"){state.completeId=null}})
                    }
                    if(state.showSettings) SettingsPanel(state,{wallpaper=it},dataSettings)
                    state.pendingConfirmation?.let { confirmation ->
                        GlassDialog(onDismissRequest=state::dismissConfirmation,title={Text("确认容量调整")},
                            text={Text(confirmation.text.ifBlank { "此操作会增大容量缺口。" })},
                            confirmButton={Action("继续保存", { state.dismissConfirmation(); confirmation.accept() }, !state.busy)},
                            dismissButton={Action("返回修改"){state.dismissConfirmation()}})
                    }
                    state.notice?.let { notice ->
                        Box(Modifier.align(Alignment.BottomCenter).padding(bottom=100.dp)) {
                            Surface(color=Color(0xFF393B43),shape=MaterialTheme.shapes.medium,shadowElevation=10.dp) {
                                Row(Modifier.padding(start=18.dp,end=8.dp),verticalAlignment=Alignment.CenterVertically) { Text(notice,Modifier.widthIn(max=260.dp).padding(vertical=12.dp),fontSize=13.sp);Action("关闭"){state.notice=null} }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable fun AppSidebar(state:AppState) {
    GlassSurface(Modifier.width(if(state.collapsed)76.dp else 212.dp).fillMaxHeight()) {
        Row(verticalAlignment=Alignment.CenterVertically) {
            Text("◈",fontSize=24.sp,color=Gold)
            if(!state.collapsed)Text("  Personal OS",fontSize=17.sp,color=Ink)
        }
        Spacer(Modifier.height(35.dp))
        pageNames.forEachIndexed { index,name ->
            Row(Modifier.fillMaxWidth().background(if(state.page==index)Color.White.copy(alpha=.09f) else Color.Transparent,MaterialTheme.shapes.medium).clickable { state.page=index }.padding(vertical=14.dp,horizontal=8.dp),verticalAlignment=Alignment.CenterVertically) {
                LucideIcon(index,if(state.page==index)Gold else Muted)
                if(!state.collapsed)Text("   $name",color=if(state.page==index)Gold else Ink,fontSize=14.sp)
            }
        }
        Spacer(Modifier.weight(1f))
        if(!state.collapsed) { SmallLabel("本地工作区");Spacer(Modifier.height(14.dp)) }
        Action(if(state.collapsed)"⚙" else "显示与数据设置"){state.showSettings=true}
        Action(if(state.collapsed)"展开" else "收起侧栏"){state.collapsed=!state.collapsed}
    }
}

@Composable fun AppHeader(state:AppState,compact:Boolean) {
    Row(Modifier.fillMaxWidth().height(46.dp),verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.SpaceBetween) {
        Column { Text(pageNames[state.page],fontSize=18.sp,color=Ink);if(!compact)SmallLabel(state.today) }
        Row(verticalAlignment=Alignment.CenterVertically) {
            Action(if(compact)"搜索" else "搜索  Ctrl K"){state.showSearch=true}
            if(compact)Action("设置"){state.showSettings=true}
            FilledTonalButton(enabled=state.loaded && !state.busy,onClick={
                if (state.data.goals.none { it.status == "active" }) {
                    state.page = 1
                    state.notice = "请先创建一个进行中的目标"
                } else state.showCreate=true
            }) {Text("＋ 新任务")}
        }
    }
}

@Composable fun SearchPanel(state:AppState) {
    var query by remember {mutableStateOf("")}
    GlassDialog(onDismissRequest={state.showSearch=false},title={Text("搜索任务与目标")},text={Column(Modifier.heightIn(max=420.dp).verticalScroll(rememberScrollState())) {
        OutlinedTextField(query,{query=it},label={Text("输入名称")},singleLine=true)
        Spacer(Modifier.height(10.dp))
        val tasks=state.data.tasks.filter{query.isNotBlank()&&it.title.contains(query,true)}.take(8)
        val goals=state.data.goals.filter{query.isNotBlank()&&it.title.contains(query,true)}
        tasks.forEach { task -> TextButton(onClick={state.selectedTaskId=task.id;state.showSearch=false}){Text("任务 · ${task.title}")} }
        goals.forEach { goal -> TextButton(onClick={state.page=1;state.selectedGoalId=goal.id;state.showSearch=false}){Text("目标 · ${goal.title}")} }
        if(query.isNotBlank()&&tasks.isEmpty()&&goals.isEmpty())EmptyState("没有匹配结果")
        if(query.isBlank())SmallLabel("也可以直接前往下方页面")
        pageNames.forEachIndexed { index,name -> Action(name){state.page=index;state.showSearch=false} }
    }},confirmButton={Action("关闭"){state.showSearch=false}})
}

@Composable fun SettingsPanel(state:AppState,onWallpaper:(Int)->Unit,dataSettings:(@Composable () -> Unit)? = null) {
    var showCapacity by remember { mutableStateOf(false) }
    var blur by remember(state.data.glassBlurDp){mutableFloatStateOf(state.data.glassBlurDp)}
    var model by remember(state.model) { mutableStateOf(state.model) }
    var secret by remember { mutableStateOf("") }
    GlassDialog(onDismissRequest={state.showSettings=false},title={Text("显示与本地数据")},text={Column(Modifier.heightIn(max=460.dp).verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(8.dp)) {
        SmallLabel("SoftGlass 原版磨砂渲染")
        Text("模糊强度 ${blur.toInt()} dp",color=Ink,fontSize=14.sp)
        Slider(value=blur,onValueChange={blur=it},valueRange=8f..24f,onValueChangeFinished={state.setGlassBlur(blur)})
        Text("向右更模糊。背景颜色透出、细节柔化；文字保持清晰，松开后保存。",fontSize=12.sp,color=Muted)
        Row { Action("云景背景"){onWallpaper(0)};Action("采样检查背景"){onWallpaper(1)} }
        Text("渲染器：${if(isRuntimeShaderEffectSupported())"原版实时着色器" else "兼容显示"}\n源码：ec6a343 · 两端共用同一份 Kotlin 源码",fontSize=12.sp,color=Muted)
        Action("每周容量与日期例外", {
            showCapacity = true
            state.loadCapacitySettings()
        }, state.loaded && !state.busy)
        dataSettings?.invoke()
        HorizontalDivider()
        SmallLabel(if (state.keyConfigured) "百炼 API Key 已配置" else "配置百炼 API Key 后可生成规划")
        val models = listOf("qwen3.7-plus", "qwen3.7-max", "qwen3.7-flash")
        Picker("百炼模型", model, models, { index -> index?.let { model = models[it] } }, allowAll = false)
        OutlinedTextField(secret,{secret=it},label={Text("百炼 API Key")},singleLine=true,visualTransformation=PasswordVisualTransformation())
        Row {
            Action("保存百炼设置", { state.saveModel(secret, model) { secret = "" } }, state.loaded && !state.busy)
            Action("测试连接", state::testModel, state.keyConfigured && !state.busy)
        }
    }},confirmButton={Action("完成"){state.showSettings=false}})
    if (showCapacity) CapacityEditor(state) { showCapacity = false }
}
