from datetime import UTC, datetime, timedelta
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select

from app.db import transaction
from app.db.models import AuditEvent, Task
from app.main import create_app


ORIGIN = "http://127.0.0.1:8765"
HEADERS = {"Authorization": "Bearer " + "s" * 40, "Origin": ORIGIN}
ROOT = "/api/v1"


@pytest.fixture
def api(tmp_path):
    moment = [datetime(2026, 11, 18, 16, 30, tzinfo=UTC)]
    app = create_app(tmp_path / "work.db", clock=lambda: moment[0], session_token="s" * 40, start_worker=False)
    with TestClient(app, base_url=ORIGIN, headers=HEADERS) as client:
        yield client, moment, app


def goal(client, **values):
    response = client.post(f"{ROOT}/goals", json={"title": "Goal", **values})
    assert response.status_code == 201, response.text
    return response.json()


def task(client, goal_id, **values):
    response = client.post(f"{ROOT}/goals/{goal_id}/tasks", json={"title": "Task", **values})
    assert response.status_code == 201, response.text
    return response.json()


def patch_task(client, row, **values):
    response = client.patch(f"{ROOT}/tasks/{row['id']}", json={"expected_revision": row["revision"], **values})
    assert response.status_code == 200, response.text
    return response.json()


def command(client, row, action, **values):
    response = client.post(f"{ROOT}/tasks/{row['id']}/{action}",
                           json={"expected_revision": row["revision"], **values})
    return response


def quota(client, day, minutes, revision=0):
    response = client.put(f"{ROOT}/availability/exceptions/{day}",
                          json={"available_minutes": minutes, "expected_revision": revision})
    assert response.status_code == 200, response.text
    return response.json()


def capacity(client, start, end):
    response = client.get(f"{ROOT}/availability/capacity", params={"start_date": start, "end_date": end})
    assert response.status_code == 200, response.text
    return response.json()


def test_goal_confirmation_remaining_count_terminal_tree_and_manual_progress(api):
    client, _, _ = api
    target = goal(client, manual_progress=99, deadline="2026-11-18")
    child = task(client, target["id"])
    path = f"{ROOT}/goals/{target['id']}"
    current = client.get(path).json()
    assert current["revision"] == 2
    assert client.post(f"{path}/complete", json={"expected_revision": 2}).json()["code"] == "CONFIRMATION_REQUIRED"
    result = client.post(f"{path}/complete", json={"expected_revision": 2, "confirmed": True}).json()
    assert (result["status"], result["remaining_unfinished_tasks"], result["manual_progress"]) == ("completed", 1, 99)
    assert client.get(f"{path}/progress").json()["percent"] == 0
    assert client.post(f"{path}/tasks", json={"title": "Denied"}).json()["code"] == "GOAL_CLOSED"
    assert client.patch(f"{ROOT}/tasks/{child['id']}", json={"expected_revision": 1, "title": "Denied"}).status_code == 409
    assert client.patch(path, json={"expected_revision": 3, "title": "Denied"}).status_code == 409
    assert client.post(f"{path}/cancel", json={"expected_revision": 3, "confirmed": True}).status_code == 409
    another = goal(client)
    canceled = client.post(f"{ROOT}/goals/{another['id']}/cancel", json={"expected_revision": 1})
    assert canceled.status_code == 200
    assert canceled.json()["status"] == "canceled"


def test_weighted_count_and_manual_progress_does_not_complete(api):
    client, _, _ = api
    target = goal(client)
    first = task(client, target["id"], estimated_minutes=120)
    assert command(client, first, "complete").json()["code"] == "CONFIRMATION_REQUIRED"
    assert command(client, first, "complete", confirmed=True).status_code == 200
    other = task(client, target["id"])
    assert other["effective_estimated_minutes"] == 60
    second = patch_task(client, other, status="in_progress", manual_progress=25)
    path = f"{ROOT}/goals/{target['id']}/progress"
    assert client.get(path).json() == {
        "percent": 75.0, "count_completion_percent": 50.0, "effective_leaf_count": 2,
        "done_leaf_count": 1, "estimated_minutes_total": 180, "default_estimate_leaf_count": 1,
    }
    second = command(client, second, "block", blocked_reason="Waiting").json()
    assert second["progress"]["percent"] == 25
    second = patch_task(client, second, status="in_progress", manual_progress=100)
    assert second["blocked_reason"] is None
    assert second["status"] == "in_progress"
    assert client.get(path).json()["count_completion_percent"] == 50
    assert command(client, second, "cancel").status_code == 200
    assert client.get(path).json()["effective_leaf_count"] == 1
    empty = goal(client)
    assert client.get(f"{ROOT}/goals/{empty['id']}/progress").json()["percent"] is None


def test_task_depth_cross_goal_parent_conversion_and_last_child(api):
    client, _, _ = api
    a, b = goal(client), goal(client)
    root = task(client, a["id"])
    root = patch_task(client, root, status="in_progress", manual_progress=5)
    path = f"{ROOT}/goals/{a['id']}/tasks"
    proposal = {"title": "Child", "parent_id": root["id"], "parent_revision": root["revision"]}
    assert client.post(path, json=proposal).json()["code"] == "CONFIRMATION_REQUIRED"
    child = task(client, a["id"], parent_id=root["id"], parent_revision=root["revision"], confirm_parent_conversion=True)
    assert client.post(path, json={"title": "Third", "parent_id": child["id"], "parent_revision": 1}).json()["code"] == "TASK_DEPTH_EXCEEDED"
    cross = client.post(f"{ROOT}/goals/{b['id']}/tasks", json=proposal)
    assert cross.json()["code"] == "TASK_PARENT_GOAL_MISMATCH"
    current = client.get(f"{ROOT}/tasks/{root['id']}").json()
    assert current["revision"] == root["revision"] + 1
    assert current["progress"]["effective_leaf_count"] == 1
    assert command(client, current, "complete", confirmed=True).status_code == 409
    assert command(client, current, "cancel").status_code == 409
    assert client.delete(f"{ROOT}/tasks/{root['id']}", params={"expected_revision": current["revision"]}).status_code == 409
    child = patch_task(client, child, title="Revised")
    assert client.delete(f"{ROOT}/tasks/{child['id']}", params={"expected_revision": child["revision"]}).status_code == 204
    current = client.get(f"{ROOT}/tasks/{root['id']}").json()
    assert current["is_parent"] and current["progress"]["percent"] is None
    assert current["revision"] == root["revision"] + 3
    assert command(client, current, "complete", confirmed=True).status_code == 409


def test_parent_completion_and_no_duplicate_workload(api):
    client, _, _ = api
    g = goal(client)
    root = task(client, g["id"], estimated_minutes=600)
    one = task(client, g["id"], parent_id=root["id"], parent_revision=1)
    two = task(client, g["id"], parent_id=root["id"], parent_revision=2)
    assert command(client, one, "cancel").status_code == 200
    assert command(client, two, "complete", confirmed=True).status_code == 200
    parent = client.get(f"{ROOT}/tasks/{root['id']}").json()
    assert parent["progress"]["estimated_minutes_total"] == 60
    assert parent["progress"]["percent"] == 100
    assert command(client, parent, "complete").status_code == 409
    assert command(client, parent, "complete", confirmed=True).json()["status"] == "done"


def test_global_capacity_due_first_date_windows_exception_and_range(api):
    client, _, _ = api
    a, b = goal(client, deadline="2026-11-19"), goal(client)
    assert client.put(f"{ROOT}/availability/rules", json={
        "expected_revision": 0, "rules": [{"weekday": 4, "available_minutes": 60},
                                          {"weekday": 5, "available_minutes": 120, "enabled": False}],
    }).status_code == 200
    quota(client, "2026-11-20", 30)
    first = task(client, a["id"], due_date="2026-11-19", estimated_minutes=40, priority_mode="manual", priority="low")
    second = task(client, b["id"], estimated_minutes=50, start_date="2026-11-19", due_date="2026-11-20")
    unscheduled = task(client, b["id"])
    whole = capacity(client, "2026-11-19", "2026-11-20")
    assert whole["gaps"] == []
    assert whole["unscheduled"] == {unscheduled["id"]: 60}
    assert whole["days"][0]["allocations"] == {first["id"]: 40, second["id"]: 20}
    assert whole["days"][1]["allocations"] == {second["id"]: 30}
    assert capacity(client, "2026-11-20", "2026-11-20")["days"] == whole["days"][1:]
    second = patch_task(client, second, status="in_progress", manual_progress=51)
    assert capacity(client, "2026-11-20", "2026-11-20")["days"][0]["allocated_minutes"] == 5
    assert client.get(f"{ROOT}/tasks/{second['id']}").json()["status"] == "in_progress"


def test_capacity_confirmation_binds_action_and_current_version(api):
    client, _, _ = api
    g = goal(client)
    path = f"{ROOT}/goals/{g['id']}/tasks"
    body = {"title": "Oversubscribed", "start_date": "2026-11-19", "estimated_minutes": 20}
    response = client.post(path, json=body)
    assert response.status_code == 409
    problem = response.json()
    assert response.headers["content-type"].startswith("application/problem+json")
    assert problem["code"] == "CAPACITY_EXCEEDED"
    assert problem["gaps"][0]["missing_minutes"] == 20
    assert client.get(path).json() == []
    token = problem["confirmation_token"]
    assert client.post(path, json={**body, "title": "Different", "confirmation_token": token}).status_code == 409
    accepted = client.post(path, json={**body, "confirmation_token": token})
    assert accepted.status_code == 201, accepted.text
    assert client.post(path, json={**body, "confirmation_token": token}).status_code == 409
    later = client.post(path, json={"title": "Past", "start_date": "2026-11-10"}).json()
    assert later["gaps"][0]["reason"] == "delayed"


def test_manual_capacity_preference_changes_recheck_other_goals(api):
    client, _, _ = api
    g = goal(client)
    rule = quota(client, "2026-11-19", 60)
    task(client, g["id"], start_date="2026-11-19")
    deletion = f"{ROOT}/availability/exceptions/2026-11-19"
    rejection = client.delete(deletion, params={"expected_revision": rule["revision"]})
    assert rejection.json()["code"] == "CAPACITY_EXCEEDED"
    assert capacity(client, "2026-11-19", "2026-11-19")["days"][0]["available_minutes"] == 60
    settings = client.patch(f"{ROOT}/settings", json={"expected_revision": 0, "default_estimated_minutes": 70})
    assert settings.json()["gaps"][0]["missing_minutes"] == 10
    assert client.get(f"{ROOT}/settings").json()["default_estimated_minutes"] == 60
    assert client.delete(deletion, params={"expected_revision": rule["revision"],
                                          "confirmation_token": rejection.json()["confirmation_token"]}).status_code == 204


def test_priority_reminders_ack_local_day_and_date_change(api):
    client, moment, app = api
    g = goal(client, deadline="2026-11-19")
    for day in ("19", "20", "21", "22", "23"):
        quota(client, f"2026-11-{day}", 500)
    soon = task(client, g["id"], due_date="2026-11-22", priority="low")
    assert soon["effective_priority"] == "high"
    later = task(client, g["id"], due_date="2026-11-23")
    assert later["effective_priority"] == "normal"
    due = task(client, g["id"], due_date="2026-11-20", priority="low", priority_mode="manual")
    assert (due["effective_priority"], due["deadline_state"], due["exceeds_goal_deadline"]) == ("low", "due_tomorrow", True)
    path = f"{ROOT}/reminders"
    item = client.get(path).json()[0]
    assert item["local_date"] == "2026-11-19"
    acknowledgment = f"{path}/{item['id']}/acknowledge"
    assert client.post(acknowledgment).status_code == 204
    assert client.post(acknowledgment).status_code == 204
    assert client.get(path).json() == []
    with transaction(app.state.engine) as db:
        assert db.scalar(select(func.count()).select_from(AuditEvent).where(AuditEvent.event_type == "reminder.ack")) == 1
    moment[0] += timedelta(days=1)
    assert client.get(path).json()[0]["deadline_state"] == "due_today"
    assert client.get(f"{ROOT}/tasks/{due['id']}").json()["revision"] == 1
    due = patch_task(client, due, due_date="2026-11-21")
    assert client.get(path).json()[0]["due_date"] == "2026-11-21"
    prefs = client.patch(f"{ROOT}/settings", json={"expected_revision": 0, "strong_reminders_enabled": False})
    assert prefs.status_code == 200
    assert client.get(path).json() == []
    assert client.get(f"{ROOT}/tasks/{due['id']}").json()["deadline_state"] == "due_tomorrow"


def test_storage_has_atomic_revision_with_two_clients(api):
    client, _, app = api
    g = goal(client)
    t = task(client, g["id"])
    barrier = Barrier(2)

    def write(title):
        barrier.wait()
        return client.patch(f"{ROOT}/tasks/{t['id']}", json={"title": title, "expected_revision": 1})

    with ThreadPoolExecutor(2) as pool:
        outcomes = list(pool.map(write, ("Left", "Right")))
    assert sorted(response.status_code for response in outcomes) == [200, 409]
    assert next(r for r in outcomes if r.status_code == 409).json()["code"] == "TASK_REVISION_CONFLICT"
    with transaction(app.state.engine) as db:
        assert db.get(Task, t["id"]).revision == 2
