package local.personalos

import kotlinx.serialization.Serializable

@Serializable enum class Status(val label: String) { TODO("待办"), DOING("进行中"), BLOCKED("阻塞"), DONE("已完成"), CANCELLED("已取消") }
@Serializable enum class Priority(val label: String) { URGENT("紧急"), HIGH("高优先级"), MEDIUM("中优先级"), LOW("低优先级") }
@Serializable data class Task(
    val id: String, val title: String, val goalId: String, val due: String,
    val status: Status = Status.TODO, val priority: Priority = Priority.MEDIUM,
    val minutes: Int = 60, val notes: String = "", val parentId: String? = null,
    val dependencies: List<String> = emptyList(),
    val revision: Int = 0,
    val start: String = "",
    val estimated: Long? = null,
    val priorityMode: String = "manual",
    val blockedReason: String = "",
    val manualProgress: Int? = null,
    val isParent: Boolean = false,
    val completedDate: String = "",
)
@Serializable data class Goal(val id: String, val title: String, val due: String, val description: String, val color: Long,
    val revision: Int = 0, val status: String = "active", val percent: Float? = null,
    val completed: Int = 0, val leafCount: Int = 0, val criteria: String = "", val manualProgress: Int? = null)
@Serializable enum class ChangeKind(val label: String) { ADD("新建任务"), MODIFY("修改任务"), MOVE("调整日期"), CANCEL("取消任务") }
@Serializable enum class Review { PENDING, ACCEPT, REJECT, APPLIED }
@Serializable data class Proposal(val id: String, val kind: ChangeKind, val taskId: String, val title: String, val due: String, val reason: String, val review: Review = Review.PENDING, val goalId: String = "os", val minutes: Int = 60)
@Serializable data class Snapshot(val schema: Int = 1, val tasks: List<Task>, val goals: List<Goal>, val proposals: List<Proposal>, val greetingDay: String = "", val greetingIndex: Int = 0, val greetingHistory: List<Int> = emptyList(), val capacity: Int = 240, val glassBlurDp: Float = OriginalMaterial.DefaultBlurDp)

expect fun currentDay(): String
expect fun dayInTimezone(timezone: String): String
expect fun shiftDay(date: String, days: Int): String
expect fun localHour(): Int
expect fun dayOfWeek(date: String): Int
expect fun localDateFromInstant(value: String, timezone: String): String
expect fun loadLocal(): String?
expect fun saveLocal(value: String)

fun validDate(date: String): Boolean {
    if (!Regex("\\d{4}-\\d{2}-\\d{2}").matches(date)) return false
    val y = date.take(4).toInt(); val m = date.substring(5,7).toInt(); val d = date.takeLast(2).toInt()
    if (y !in 2000..2100 || m !in 1..12) return false
    val leap = y % 4 == 0 && (y % 100 != 0 || y % 400 == 0)
    return d in 1..listOf(31, if(leap)29 else 28,31,30,31,30,31,31,30,31,30,31)[m-1]
}
fun validateTask(task: Task, tasks: List<Task>) {
    require(task.title.isNotBlank()) { "请填写任务标题" }
    require(validDate(task.due)) { "日期格式应为 YYYY-MM-DD，且日期有效（2000–2100）" }
    require(task.minutes in 5..1440) { "预计耗时应在 5–1440 分钟之间" }
    require(task.parentId != task.id) { "不能以自己作为父任务" }
    if (task.parentId != null) {
        val parent = tasks.find { it.id == task.parentId }
        require(parent != null && parent.parentId == null) { "仅支持两级任务，且父任务必须存在" }
        require(parent.goalId == task.goalId) { "子任务与父任务需要属于同一目标" }
        require(tasks.none { it.parentId == task.id }) { "已有子任务的任务不能再作为子任务" }
    }
    require(task.dependencies.distinct().size == task.dependencies.size) { "依赖重复" }
    val all = tasks.filter { it.id != task.id } + task
    fun reaches(id: String, visited: Set<String>): Boolean {
        if (id == task.id) return true
        if (id in visited) return false
        val explicit = all.find { it.id == id }?.dependencies.orEmpty()
        val childCompletion = all.filter { it.parentId == id }.map { it.id }
        return (explicit + childCompletion).any { reaches(it, visited + id) }
    }
    require(task.dependencies.all { dep -> dep != task.id && all.any { it.id == dep } && !reaches(dep,emptySet()) }) { "任务依赖不存在或形成循环" }
}
fun canComplete(task: Task, tasks: List<Task>): Boolean =
    tasks.filter { it.parentId == task.id }.all { it.status in listOf(Status.DONE,Status.CANCELLED) } &&
    task.dependencies.all { id -> tasks.any { it.id == id && it.status == Status.DONE } }
fun workload(tasks: List<Task>, date: String): Int = tasks.filter { it.due == date && it.status !in listOf(Status.DONE,Status.CANCELLED) && tasks.none { child -> child.parentId == it.id } }.sumOf { it.minutes }
fun applyProposals(tasks: List<Task>, proposals: List<Proposal>): List<Task> {
    var result = tasks
    proposals.filter { it.review == Review.ACCEPT }.forEach { p ->
        result = when(p.kind) {
            ChangeKind.ADD -> result + Task(p.taskId, p.title, p.goalId, p.due, minutes=p.minutes)
            ChangeKind.MODIFY -> result.map { if(it.id == p.taskId) it.copy(title=p.title, minutes=p.minutes) else it }
            ChangeKind.MOVE -> result.map { if(it.id == p.taskId) it.copy(due=p.due) else it }
            ChangeKind.CANCEL -> result.map { if(it.id == p.taskId) it.copy(status=Status.CANCELLED) else it }
        }
    }
    result.forEach { validateTask(it,result) }
    require(result.map { it.id }.distinct().size == result.size) { "任务编号重复" }
    return result
}
