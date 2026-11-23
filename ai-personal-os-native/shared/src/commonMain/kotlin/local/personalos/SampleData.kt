package local.personalos

fun sampleSnapshot(today: String): Snapshot {
    fun day(n:Int) = shiftDay(today,n)
    val goals = listOf(
        Goal("math","学习高等数学",day(21),"把微积分的知识点串起来，完成本月的习题与复盘。",0xFFDAE6A8),
        Goal("cpp","提升 C++ 编程能力",day(30),"掌握常用数据结构与现代 C++，为计算机竞赛打好基础。",0xFF9FDECB),
        Goal("os","开发 AI Personal OS",day(14),"完成个人工作台 V0.1，用真实交互验证规划与执行流程。",0xFFD2B7EF)
    )
    val tasks = listOf(
        Task("t1","完成微积分第二章习题","math",today,Status.DOING,Priority.HIGH,90,"重点复习极限与连续。先处理标记的三道错题。"),
        Task("t2","整理极限与连续的错题","math",today,minutes=30,parentId="t1"),
        Task("t3","练习二分查找与边界处理","cpp",today,Status.TODO,Priority.HIGH,60,"写清循环不变量，再提交练习。"),
        Task("t4","完成工作台原型交互","os",today,Status.DOING,Priority.HIGH,120,"验证任务详情、创建、筛选与 AI 草案审核。"),
        Task("t5","补充任务详情空状态","os",today,minutes=30,parentId="t4"),
        Task("t6","整理竞赛报名材料","cpp",day(-1),Status.BLOCKED,Priority.HIGH,30,"等待指导老师确认参赛名单。"),
        Task("t7","阅读 RAII 与智能指针","cpp",today,Status.DONE,Priority.MEDIUM,45),
        Task("t8","复习泰勒公式应用","math",day(1),minutes=90),
        Task("t9","实现链表与迭代器练习","cpp",day(2),minutes=120,dependencies=listOf("t3")),
        Task("t10","验证原生玻璃材质","os",day(1),Status.TODO,Priority.HIGH,180),
        Task("t11","整理阶段项目说明","os",day(1),minutes=120,dependencies=listOf("t4")),
        Task("t12","每周错题回顾","math",day(4),minutes=60),
        Task("t13","完成函数图像练习","math",day(-2),Status.DONE,minutes=60),
        Task("t14","旧版静态看板整理","os",day(3),Priority.LOW.let{Status.TODO},Priority.LOW,45),
        Task("t15","竞赛模拟题组","cpp",day(5),minutes=150)
    )
    return Snapshot(tasks=tasks,goals=goals,proposals=sampleProposals(today))
}
fun sampleProposals(today:String) = listOf(
    Proposal("p1",ChangeKind.ADD,"plan-notes","补充原生 App 验证记录",shiftDay(today,3),"Windows 与 Android 需要分别记录材质与交互表现，建议预留一次验证。",minutes=45),
    Proposal("p2",ChangeKind.MODIFY,"t3","二分查找：完成 3 道边界练习",today,"把宽泛的练习缩成可完成的小块，预计耗时由 60 分钟调整为 45 分钟。",goalId="cpp",minutes=45),
    Proposal("p3",ChangeKind.MOVE,"t11","",shiftDay(today,3),"明天已安排 300 分钟，超过 240 分钟容量；说明文档依赖原型完成，可顺延两天。"),
    Proposal("p4",ChangeKind.CANCEL,"t14","",shiftDay(today,3),"旧版静态看板内容已被原生工作台覆盖，建议取消，避免重复维护。")
)

// 原创短句；每个情境 7 条，共 49 条。
val greetings = listOf(
    "早上好，先给今天找个轻巧的开头。","早，清单醒了，你可以慢慢来。","新的一天，先挑一件最想做的事。","早上好，今天的第一步由你决定。","早，先把最费脑的事留个位置。","桌面已就位，今天从哪件事开始？","早上好，让第一件小事带个头。",
    "下午好，给手头的事收一收尾。","午后的清单，还有一点发挥空间。","下午好，换个姿势再推进一点。","今天过半，看看哪件事值得继续。","下午好，先把眼前这一小块完成。","可以给进度条添一小格了。","午后适合把散着的线头理顺。",
    "晚上好，给今天留一个舒服的收尾。","夜色到了，清单也可以少一点。","晚上好，挑一件做完就收工的事。","今天已经走了很远，剩下的慢慢安排。","晚上好，留几分钟看看今天的进展。","把未完的事安放好，再好好休息。","今晚的任务，适合短一点、清楚一点。",
    "周末好，清单里也给休息留个位置。","今天可以按自己的节奏来。","周末的计划，不妨松一点。","给喜欢的事情一点完整的时间。","周末好，完成一小件也算数。","不用填满今天，留白也很好。","休息和推进，今天可以各占一半。",
    "今天的安排有点满，先选最要紧的一件。","清单很热闹，我们一件一件来。","先让最重要的事排到前面。","事情不少，先别让它们同时开口。","今天适合做减法，留住真正要做的事。","任务有点拥挤，可以给明天挪个位置。","先做最有把握完成的那一小步。",
    "进度不错，按这个节奏继续就好。","又完成了一点，清单轻了不少。","今天推进得挺顺，下一件也慢慢来。","已完成的事情，值得看一眼。","进度条在往前走，你也是。","收尾越来越近，稳稳地继续。","今天的完成记录，已经有点分量了。",
    "有任务快到期了，先看一眼时间安排。","截止日期靠近了，给重要的事让个位。","先把快到期的这一件安排清楚。","有个小提醒：最近几天需要留点余量。","今天可以先处理离终点最近的任务。","时间有点紧，先把范围收小一些。","临近截止的事，适合拆成下一步来做。"
)
fun greetingGroup(today:String,tasks:List<Task>,hour:Int):Int = when {
    tasks.any { it.status !in listOf(Status.DONE,Status.CANCELLED) && it.due < today } -> 6
    workload(tasks,today)>240 -> 4
    tasks.count { it.due == today && it.status == Status.DONE }>=3 -> 5
    dayOfWeek(today)>=6 -> 3
    hour<12 -> 0
    hour<18 -> 1
    else -> 2
}
