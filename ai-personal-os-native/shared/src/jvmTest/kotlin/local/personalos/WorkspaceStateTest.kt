package local.personalos

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.put
import kotlin.test.*

class WorkspaceStateTest {
    private class Transport(
        val reply: (method: String, path: String, body: String?) -> Pair<Int, String>,
    ) : BackendTransport {
        override fun request(method: String, path: String, body: String?, key: String?): String {
            val (status, content) = reply(method, path.removePrefix("/api/v1"), body)
            return buildJsonObject { put("status", status); put("body", content) }.toString()
        }

        override fun setCredential(secret: String, model: String) = error("Unexpected credential request")
    }

    private suspend fun AppState.idle() = withTimeout(5_000) { while (busy) delay(5) }
    private fun state(scope: CoroutineScope, transport: Transport, day: (String) -> String = { "2026-11-21" }) =
        AppState(transport, scope, day, { null }, {})

    @Test fun savedGoalClosesEditorEvenWhenRefreshFails(): Unit = runBlocking {
        var created = 0
        var closed = false
        val state = state(this, Transport { method, path, _ ->
            when (method to path) {
                "POST" to "/goals" -> {
                    created++
                    201 to """{"id":"saved","title":"复习","revision":1,"status":"active"}"""
                }
                "GET" to "/settings" -> 503 to """{"detail":"读失败"}"""
                else -> error(path)
            }
        })
        state.saveGoal(null, "复习", "", "", "") { closed = true }
        state.idle()
        assertTrue(closed)
        assertEquals(1, created)
        assertEquals("saved", state.selectedGoalId)
        assertEquals("复习", state.data.goals.single().title)
        assertNotNull(state.error)
    }

    @Test fun savedTaskClosesEditorEvenWhenRefreshFails(): Unit = runBlocking {
        var closed = false
        val state = state(this, Transport { method, path, _ ->
            when (method to path) {
                "POST" to "/goals/g/tasks" -> 201 to """{"id":"t","goal_id":"g","title":"复习","revision":1,"status":"todo"}"""
                "GET" to "/settings" -> 503 to """{"detail":"读失败"}"""
                else -> error(path)
            }
        })
        state.saveTask(null, "g", "复习", "", "", "", null, null, null, false) { closed = true }
        state.idle()
        assertTrue(closed)
        assertEquals("t", state.data.tasks.single().id)
        assertNotNull(state.error)
    }

    @Test fun refreshUsesTheWorkspaceDateAndUpdatesRemindersAfterMidnight(): Unit = runBlocking {
        var day = "2026-11-21"
        val queries = mutableListOf<String>()
        val state = state(this, Transport { _, path, _ ->
            when {
                path == "/settings" -> 200 to """{"timezone":"America/New_York"}"""
                path.startsWith("/goals?") -> 200 to "[]"
                path.startsWith("/availability/capacity?") -> {
                    queries.add(path)
                    200 to """{"days":[],"gaps":[]}"""
                }
                path == "/reminders" -> 200 to """[{"id":"$day","local_date":"$day"}]"""
                path == "/model-connection" -> 200 to "{}"
                else -> error(path)
            }
        }) { zone -> if (zone == "America/New_York") day else "2026-11-22" }
        state.refresh()
        state.idle()
        assertEquals("2026-11-21", state.today)
        day = "2026-11-22"
        assertTrue(state.dayChanged())
        state.refresh()
        state.idle()
        assertEquals(day, state.today)
        assertEquals(day, state.reminders.single().string("local_date"))
        assertTrue(queries.first().endsWith("start_date=2026-11-21&end_date=2026-11-27"))
        assertTrue(queries.last().endsWith("start_date=2026-11-22&end_date=2026-11-28"))
        assertFalse(state.dayChanged())
    }

    @Test fun draftsAndReviewEditsFollowEachGoalAcrossNavigation(): Unit = runBlocking {
        val queries = mutableListOf<String>()
        val state = state(this, Transport { _, path, _ ->
            when {
                path.startsWith("/planning/proposals?") -> {
                    queries.add(path)
                    if ("goal_id=a&" in path && queries.size > 1)
                        200 to """[{"id":"new-plan","review_status":"draft"},{"id":"a-plan","review_status":"draft"}]"""
                    else if ("goal_id=a&" in path) 200 to """[{"id":"a-plan","review_status":"draft"}]"""
                    else 200 to "[]"
                }
                path == "/planning/proposals/a-plan" ->
                    200 to """{"id":"a-plan","goal_id":"a","revision":2,"review_status":"draft","items":[{"id":"item-a"}]}"""
                else -> error(path)
            }
        })
        state.selectPlanningGoal("a")
        state.loadPlanningGoal("a")
        state.idle()
        val decision = buildJsonObject { put("item_id", "item-a"); put("decision", "accept") }
        state.decide("item-a", decision)
        state.page = 0
        state.selectPlanningGoal("b")
        state.loadPlanningGoal("b")
        state.idle()
        assertTrue(state.planningLoaded)
        assertNull(state.draft)
        assertEquals(emptyMap(), state.reviewDecisions)
        state.page = 3
        state.selectPlanningGoal("a")
        state.loadPlanningGoal("a")
        state.idle()
        assertEquals(decision, state.reviewDecisions.getValue("item-a"))
        assertEquals(listOf("a", "b", "a"), queries.map { it.substringAfter("goal_id=").substringBefore('&') })
    }

    @Test fun anAppliedDraftStaysAppliedWhenReadsFail(): Unit = runBlocking {
        var saved = false
        val state = state(this, Transport { method, path, _ ->
            when {
                method == "POST" && path == "/planning/proposals/plan/apply" -> {
                    saved = true
                    200 to """{"revision":3}"""
                }
                saved -> 503 to """{"detail":"读失败"}"""
                path.startsWith("/planning/proposals?") -> 200 to """[{"id":"plan","review_status":"draft"}]"""
                path == "/planning/proposals/plan" ->
                    200 to """{"id":"plan","goal_id":"g","revision":2,"review_status":"draft","items":[{"id":"item"}]}"""
                else -> error(path)
            }
        })
        state.selectPlanningGoal("g")
        state.loadPlanningGoal("g")
        state.idle()
        state.decide("item", buildJsonObject { put("item_id", "item"); put("decision", "accept") })
        state.applyDraft(state.reviewDecisions, emptyMap())
        state.idle()
        assertTrue(saved)
        assertEquals("applied", state.draft?.string("review_status"))
        assertEquals("accept", state.draft?.objects("items")?.single()?.string("review_decision"))
        assertEquals("已应用选中的建议，草案详情暂时无法刷新。", state.notice)
    }

    @Test fun editingOneWeekdayPreservesOtherRulesAndDateExceptions(): Unit = runBlocking {
        var submitted: JsonObject? = null
        val first = """{"weekday":1,"available_minutes":45,"enabled":true}"""
        val second = """{"weekday":2,"available_minutes":120,"enabled":false}"""
        val state = state(this, Transport { method, path, body ->
            when (method to path) {
                "GET" to "/availability/rules" -> 200 to """{"revision":7,"rules":[$first,$second]}"""
                "GET" to "/availability/exceptions" -> 200 to """[{"date":"2026-11-21","available_minutes":0,"revision":1}]"""
                "PUT" to "/availability/rules" -> {
                    submitted = Json.parseToJsonElement(checkNotNull(body)).jsonObject
                    200 to """{"revision":8,"rules":${submitted?.get("rules")}}"""
                }
                "GET" to "/settings" -> 503 to """{"detail":"读失败"}"""
                else -> error(path)
            }
        })
        state.loadCapacitySettings()
        state.idle()
        state.setWeeklyRule(1, 90, true)
        state.idle()
        val body = assertNotNull(submitted)
        val rules = body.objects("rules")
        assertEquals(7, body.int("expected_revision"))
        assertEquals(listOf(90, 120), rules.map { it.int("available_minutes") })
        assertFalse(rules.last().flag("enabled"))
        assertEquals(0, state.capacitySettings?.exceptions?.single()?.minutes)
        assertEquals(8, state.capacitySettings?.revision)
    }
}
