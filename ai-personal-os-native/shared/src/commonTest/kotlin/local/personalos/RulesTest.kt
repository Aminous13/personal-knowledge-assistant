package local.personalos

import kotlin.test.*

class RulesTest {
    @Test fun oldTransparencySettingPreservesTasksAndGetsBlurDefault() {
        val codec=kotlinx.serialization.json.Json{ignoreUnknownKeys=true}
        val old="""{"tasks":[{"id":"keep","title":"保留任务","goalId":"g","due":"2026-11-20"}],"goals":[],"proposals":[],"glassOpacity":0.25}"""
        val restored=codec.decodeFromString<Snapshot>(old)
        assertEquals("保留任务",restored.tasks.single().title)
        assertEquals(12f,restored.glassBlurDp)
    }
    private val root = Task("a", "根任务", "g", "2026-11-19")
    @Test fun rejectsThirdLevel() {
        val child = root.copy(id = "b", parentId = "a")
        assertFailsWith<IllegalArgumentException> { validateTask(root.copy(id = "c", parentId = "b"), listOf(root, child)) }
    }
    @Test fun rejectsDependencyCycle() {
        val child = root.copy(id = "b", dependencies = listOf("a"))
        assertFailsWith<IllegalArgumentException> { validateTask(root.copy(dependencies = listOf("b")), listOf(root, child)) }
    }
    @Test fun rejectsOrphanAndInvalidDate() {
        assertFailsWith<IllegalArgumentException> { validateTask(root.copy(parentId = "missing"), listOf(root)) }
        assertFailsWith<IllegalArgumentException> { validateTask(root.copy(due = "2026-02-30"), listOf(root)) }
    }
    @Test fun appliesOnlyApprovedChanges() {
        val changes = listOf(Proposal("p", ChangeKind.MOVE, "a", "", "2026-11-20", "避开冲突", Review.ACCEPT), Proposal("q", ChangeKind.CANCEL, "a", "", "", "取消", Review.REJECT))
        val result = applyProposals(listOf(root), changes)
        assertEquals("2026-11-20", result.single().due)
        assertEquals(Status.TODO, result.single().status)
    }
    @Test fun pendingNeverMutatesTasks() { assertEquals(listOf(root), applyProposals(listOf(root), listOf(Proposal("p", ChangeKind.CANCEL, "a", "", "", "")))) }
    @Test fun capacityExcludesCompletedAndCancelled() {
        assertEquals(60, workload(listOf(root.copy(minutes=60), root.copy(id="b",status=Status.DONE)), root.due))
    }
    @Test fun parentCannotCompleteBeforeChildren() { assertFalse(canComplete(root, listOf(root,root.copy(id="b",parentId="a")))) }
    @Test fun childCannotDependOnItsParent() {
        val child=root.copy(id="child",parentId="a",dependencies=listOf("a"))
        assertFailsWith<IllegalArgumentException>{validateTask(child,listOf(root,child))}
    }
    @Test fun rejectsIndirectCycleThroughChildCompletion() {
        val child=root.copy(id="child",parentId="a",dependencies=listOf("other"))
        val other=root.copy(id="other",dependencies=listOf("a"))
        assertFailsWith<IllegalArgumentException>{validateTask(other,listOf(root,child,other))}
    }
}
