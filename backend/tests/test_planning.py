from datetime import datetime, timezone
from threading import Event, Thread

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.db import transaction
from app.db.models import AuditEvent, PlanningApplication, Proposal, Task
from app.main import create_app
from app.modules.planning import Worker


PREFIX = "/api/v1"
PLANS = PREFIX + "/planning/proposals"
NOW = datetime(2026, 11, 19, 8, tzinfo=timezone.utc)


def create_item(ref, title, **changes):
    return {"operation": "create", "temporary_ref": ref, "changes": {"title": title, **changes}}


class Model:
    def __init__(self):
        self.items = []
        self.context = None
        self.callback = None
        self.calls = 0

    def generate(self, *, model, api_key, system, context, schema):
        self.calls += 1
        self.context = context
        if self.callback:
            self.callback()
        return {"items": self.items, "summary": "Plan", "goal_suggestion": "Optional"}, {"total_tokens": 9}


class Keys:
    def get(self, reference):
        return "test-only"


@pytest.fixture
def env(tmp_path):
    model = Model()
    app = create_app(tmp_path / "planning.db", gateway=model, credentials=Keys(),
                     clock=lambda: NOW, start_worker=False, session_token="planning-test")
    origin = "http://127.0.0.1:8765"
    with TestClient(app, base_url=origin, headers={
        "Origin": origin, "Authorization": "Bearer planning-test"
    }) as client:
        response = client.post(PREFIX + "/goals", json={"title": "Example"})
        assert response.status_code == 201, response.text
        worker = Worker(app.state.engine, model, Keys(), lambda: NOW)
        yield client, worker, model, response.json()["id"]
        worker.stop()


def enqueue(env, key="enqueue", **body):
    client, _, _, goal = env
    return client.post(PLANS, json={"goal_id": goal, "mode": "decompose", **body},
                       headers={"Idempotency-Key": key})


def generate(env, items):
    client, worker, model, _ = env
    model.items = items
    response = enqueue(env)
    assert response.status_code == 202, response.text
    assert worker.run_once()
    return client.get(PLANS + "/" + response.json()["id"]).json()


def apply(env, plan, decisions, key="apply", **extra):
    return env[0].post(PLANS + "/" + plan["id"] + "/apply", headers={"Idempotency-Key": key},
                       json={"expected_revision": plan["revision"], "decisions": decisions, **extra})


def decision(item, kind="accept", **extra):
    return {"item_id": item["id"], "decision": kind, **extra}


def test_review_is_atomic_and_replay_is_independent_of_decision_order(env):
    client, worker, model, goal_id = env
    plan = generate(env, [create_item("child", "Child", parent_temporary_ref="parent"),
                          create_item("parent", "Parent"), create_item("skip", "Skip")])
    assert plan["review_status"] == "draft", plan
    assert len(model.context["daily_capacity"]) == 14
    assert model.context["goal"]["id"] == goal_id
    child, parent, skip = plan["items"]
    assert len(client.get(PREFIX + f"/goals/{goal_id}/tasks").json()) == 0
    assert apply(env, plan, [decision(child)]).json()["code"] == "PROPOSAL_DEPENDENCY_INVALID"
    choices = [decision(child), decision(parent, "modified_accept", changes={"title": "Edited"})]
    first = apply(env, plan, choices)
    assert first.status_code == 200, first.text
    replay = apply(env, plan, list(reversed(choices)))
    assert replay.json() == first.json()
    assert apply(env, plan, [decision(parent)]).json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert apply(env, plan, choices, key="different").json()["code"] == "PROPOSAL_ALREADY_APPLIED"
    with transaction(worker.engine) as db:
        tasks = {t.title: t for t in db.scalars(select(Task))}
        assert set(tasks) == {"Edited", "Child"}
        assert tasks["Child"].parent_id == tasks["Edited"].id
        assert len(db.scalars(select(PlanningApplication)).all()) == 1
    saved = client.get(PLANS + "/" + plan["id"]).json()
    assert [i["review_decision"] for i in saved["items"]] == ["accept", "modified_accept", "reject"]


@pytest.mark.parametrize("items", [
    [create_item("x", "Bad", priority_mode="manual")],
    [create_item("x", "Bad", date_locked=True)],
    [create_item("x", "Bad", due_date="2030-06-01")],
    [create_item("x", "A"), create_item("x", "B")],
    [create_item("x", "Child", parent_temporary_ref="missing")],
    [create_item("a", "A", parent_temporary_ref="b"), create_item("b", "B", parent_temporary_ref="a")],
    [create_item("x", "Bad", estimated_minutes=-3)],
    [{"operation": "cancel", "target_task_id": "not-a-uuid", "changes": {}}],
])
def test_invalid_output_never_becomes_a_draft(env, items):
    result = generate(env, items)
    assert (result["generation_status"], result["review_status"], result["last_error_code"]) == (
        "failed", None, "AI_OUTPUT_INVALID")
    assert result["items"] == []


def test_changed_goal_and_item_review_versions_are_checked(env):
    client, _, _, goal = env
    plan = generate(env, [create_item("a", "A")])
    changes = [decision(plan["items"][0])]
    assert apply(env, {**plan, "revision": 999}, changes).status_code == 409
    res = client.post(PREFIX + f"/goals/{goal}/tasks", json={"title": "Concurrent"})
    assert res.status_code == 201, res.text
    assert apply(env, plan, changes).json()["code"] == "GOAL_REVISION_CONFLICT"
    assert client.get(PLANS + "/" + plan["id"]).json()["review_status"] == "draft"


def test_pending_cancel_retry_recovery_and_late_result(env):
    client, worker, model, goal = env
    canceled = enqueue(env).json()
    assert enqueue(env).json()["id"] == canceled["id"]
    assert enqueue(env, planning_note="different").json()["code"] == "IDEMPOTENCY_KEY_REUSED"
    body = {"expected_revision": canceled["revision"]}
    assert client.post(PLANS + "/" + canceled["id"] + "/cancel", json=body).json()["generation_status"] == "canceled"
    running = enqueue(env, "next").json()
    claimed = worker.claim()
    assert claimed.proposal_id == running["id"]
    worker.recover()
    worker.execute(claimed)
    interrupted = client.get(PLANS + "/" + running["id"]).json()
    assert interrupted["generation_status"] == "interrupted"
    response = client.post(PLANS + "/" + running["id"] + "/retry",
                           json={"expected_revision": interrupted["revision"]}, headers={"Idempotency-Key": "retry"})
    retry = response.json()
    assert response.status_code == 202 and retry["id"] != running["id"]
    assert retry["retry_of_proposal_id"] == running["id"]
    assert worker.run_once()
    assert client.get(PLANS + "/" + retry["id"]).json()["review_status"] == "draft"


def test_model_call_releases_sqlite_transaction(env):
    client, worker, model, goal = env
    started, release = Event(), Event()
    def wait_for_write():
        started.set()
        assert release.wait(10)
    model.callback = wait_for_write
    plan = enqueue(env).json()
    thread = Thread(target=worker.run_once)
    thread.start()
    try:
        assert started.wait(5)
        other = client.post(PREFIX + "/goals", json={"title": "Parallel"})
        assert other.status_code == 201, other.text
        current = client.get(PLANS + "/" + plan["id"]).json()
        assert current["generation_status"] == "running"
        assert client.post(PLANS + "/" + plan["id"] + "/cancel",
                           json={"expected_revision": current["revision"]}).status_code == 409
    finally:
        release.set()
        thread.join(10)
    assert client.get(PLANS + "/" + plan["id"]).json()["review_status"] == "draft"


def test_reparent_accepted_child_and_confirm_progressed_parent(env):
    client, worker, model, goal = env
    existing = client.post(PREFIX + f"/goals/{goal}/tasks", json={"title": "Existing"}).json()
    parent = client.patch(PREFIX + "/tasks/" + existing["id"], json={
        "status": "in_progress", "manual_progress": 45, "expected_revision": existing["revision"]}).json()
    plan = generate(env, [create_item("parent", "Original"), create_item("child", "Child", parent_temporary_ref="parent")])
    child = plan["items"][1]
    incomplete = decision(child, "modified_accept", changes={"title": "Moved"})
    assert apply(env, plan, [incomplete]).json()["code"] == "PROPOSAL_DEPENDENCY_INVALID"
    replacement = decision(child, "modified_accept", changes={"title": "Moved", "parent_task_id": parent["id"]})
    assert apply(env, plan, [replacement]).json()["code"] == "CONFIRMATION_REQUIRED"
    res = apply(env, plan, [replacement], parent_confirmations={parent["id"]: parent["revision"]})
    assert res.status_code == 200, res.text
    new_id = res.json()["created_task_ids"]["child"]
    assert client.get(PREFIX + "/tasks/" + new_id).json()["parent_id"] == parent["id"]


def test_capacity_rechecked_on_apply_and_cannot_be_overridden(env):
    client, _, _, _ = env
    day = NOW.date().isoformat()
    calendar = PREFIX + "/availability/exceptions/" + day
    config = client.put(calendar, json={"available_minutes": 60, "expected_revision": 0})
    assert config.status_code == 200
    plan = generate(env, [create_item("x", "Scheduled", due_date=day, estimated_minutes=60)])
    assert plan["review_status"] == "draft", plan
    assert client.put(calendar, json={"available_minutes": 10, "expected_revision": config.json()["revision"]}).status_code == 200
    choices = [decision(plan["items"][0])]
    denied = apply(env, plan, choices)
    assert denied.json()["code"] == "CAPACITY_EXCEEDED" and "confirmation_token" not in denied.json()
    assert apply(env, plan, choices, confirmation_token="pretend").status_code == 422
    assert client.get(PLANS + "/" + plan["id"]).json()["review_status"] == "draft"


@pytest.mark.parametrize("operation,fields", [("update", {"priority": "urgent"}), ("reschedule", {"due_date": "2026-11-20"})])
def test_existing_manual_priority_and_locked_dates_are_protected(env, operation, fields):
    client, _, _, goal = env
    task = client.post(PREFIX + f"/goals/{goal}/tasks", json={"title": "Mine", "priority_mode": "manual", "date_locked": True}).json()
    plan = generate(env, [{"operation": operation, "target_task_id": task["id"], "changes": fields}])
    assert plan["last_error_code"] == "AI_OUTPUT_INVALID"
    current = client.get(PREFIX + "/tasks/" + task["id"]).json()
    assert current["revision"] == task["revision"]


def test_summary_only_proposal_can_be_discarded(env):
    client, _, _, _ = env
    plan = generate(env, [])
    response = client.post(PLANS + "/" + plan["id"] + "/discard", json={"expected_revision": plan["revision"]})
    assert response.json()["generation_status"] == "succeeded"
    assert response.json()["review_status"] == "discarded"
    assert plan["result_summary"]["goal_suggestion"] == "Optional"


@pytest.mark.parametrize("statement", [
    "INSERT INTO TASKS", "UPDATE PLANNING_PROPOSALS", "INSERT INTO PLANNING_APPLICATIONS", "INSERT INTO AUDIT_EVENTS"
])
def test_mid_application_failures_roll_back_all_side_effects(env, statement):
    client, worker, _, goal_id = env
    plan = generate(env, [create_item("x", "Atomic")])
    original_goal = client.get(PREFIX + "/goals/" + goal_id).json()["revision"]
    def fail_write(conn, cursor, sql, parameters, context, executemany):
        if sql.upper().startswith(statement):
            raise RuntimeError("injected write failure")
    event.listen(worker.engine, "before_cursor_execute", fail_write)
    try:
        with pytest.raises(RuntimeError, match="injected write failure"):
            apply(env, plan, [decision(plan["items"][0])])
    finally:
        event.remove(worker.engine, "before_cursor_execute", fail_write)
    with transaction(worker.engine) as db:
        assert db.scalar(select(Task.id)) is None
        assert db.scalar(select(PlanningApplication.id)) is None
        assert db.scalar(select(AuditEvent.id).where(AuditEvent.event_type == "proposal.applied")) is None
    saved = client.get(PLANS + "/" + plan["id"]).json()
    assert saved["review_status"] == "draft" and saved["items"][0]["review_decision"] is None
    assert client.get(PREFIX + "/goals/" + goal_id).json()["revision"] == original_goal
    assert apply(env, plan, [decision(plan["items"][0])]).status_code == 200


def test_settlement_retries_database_busy_without_calling_model_again(env):
    client, worker, model, _ = env
    plan = enqueue(env).json()
    claim = worker.claim()
    busy = Event()

    def small_timeout(connection, record, proxy):
        connection.execute("PRAGMA busy_timeout = 30")

    def saw_busy(context):
        if "locked" in str(context.original_exception):
            busy.set()

    event.listen(worker.engine, "checkout", small_timeout)
    event.listen(worker.engine, "handle_error", saw_busy)
    try:
        with transaction(worker.engine, write=True):
            thread = Thread(target=worker.execute, args=(claim,))
            thread.start()
            assert busy.wait(5)
        thread.join(timeout=10)
    finally:
        event.remove(worker.engine, "checkout", small_timeout)
        event.remove(worker.engine, "handle_error", saw_busy)
    assert not thread.is_alive()
    result = client.get(PLANS + "/" + plan["id"]).json()
    assert result["generation_status"] == "succeeded" and model.calls == 1


def test_replaced_attempt_id_prevents_old_result_writes(env):
    client, worker, model, _ = env
    plan = enqueue(env).json()
    def replace_attempt():
        with transaction(worker.engine, write=True) as db:
            row = db.get(Proposal, plan["id"])
            row.attempt_id = "00000000-0000-4000-8000-000000000001"
    model.items = [create_item("x", "Too late")]
    model.callback = replace_attempt
    assert worker.run_once()
    result = client.get(PLANS + "/" + plan["id"]).json()
    assert result["generation_status"] == "running" and result["items"] == []


def test_context_omits_other_goals_but_respects_their_capacity(env):
    client, worker, model, goal = env
    day = NOW.date().isoformat()
    assert client.put(PREFIX + "/availability/exceptions/" + day, json={
        "available_minutes": 60, "expected_revision": 0}).status_code == 200
    other = client.post(PREFIX + "/goals", json={"title": "Private Goal"}).json()
    private_task = client.post(PREFIX + f"/goals/{other['id']}/tasks", json={
        "title": "Private Task", "due_date": day, "estimated_minutes": 40}).json()
    result = generate(env, [create_item("x", "Too much", priority="urgent", due_date=day, estimated_minutes=30)])
    assert result["last_error_code"] == "AI_OUTPUT_INVALID"
    snapshot = model.context
    assert snapshot["daily_capacity"][0]["available_to_goal_minutes"] == 20
    assert other["id"] not in str(snapshot) and private_task["id"] not in str(snapshot)
    assert "Private" not in str(snapshot)
