from typing import Annotated
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import select

from app.api.dependencies import ReadDb, WriteDb, work
from app.api.schemas import Block, Confirm, GoalCreate, GoalPatch, GoalRead, GoalStatus, ProgressRead, TaskCreate, TaskPatch, TaskRead, TaskStatus
from app.core.idempotency import fingerprint
from app.db import check_revision, get, revise
from app.db.models import Goal, Task
from app.modules.audit import record
from app.modules.goals import close_goal, edit_goal, goal_view
from app.modules.work import GOAL_VERSION, TASK_VERSION, active_goal


router = APIRouter()
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
VersionQuery = Annotated[int, Query(ge=1)]
TokenQuery = Annotated[str | None, Query(max_length=256)]


@router.get("/goals", response_model=list[GoalRead])
def list_goals(db: ReadDb, status: GoalStatus | None = None, limit: Limit = 50, offset: Offset = 0):
    statement = select(Goal).order_by(Goal.updated_at.desc(), Goal.id).limit(limit).offset(offset)
    if status is not None:
        statement = statement.where(Goal.status == status)
    return [goal_view(db, goal) for goal in db.scalars(statement)]


@router.post("/goals", status_code=201, response_model=GoalRead)
def create_goal(body: GoalCreate, request: Request, db: WriteDb):
    goal = Goal(**body.model_dump())
    db.add(goal)
    db.flush()
    record(db, request.state.request_id, "goal.created", "goal", goal.id)
    return goal_view(db, goal)


@router.get("/goals/{goal_id}", response_model=GoalRead)
def goal_detail(goal_id: UUID, db: ReadDb):
    return goal_view(db, get(db, Goal, str(goal_id)))


@router.patch("/goals/{goal_id}", response_model=GoalRead)
def patch_goal(goal_id: UUID, body: GoalPatch, request: Request, db: WriteDb):
    goal = get(db, Goal, str(goal_id))
    fields = body.model_dump(exclude_unset=True, exclude={"expected_revision"})
    result = edit_goal(db, goal, body.expected_revision, fields)
    if result["revision"] != body.expected_revision:
        record(db, request.state.request_id, "goal.updated", "goal", goal.id, fields=sorted(fields))
    return result


def close(goal_id, body, request, db, status):
    goal = get(db, Goal, str(goal_id))
    result = close_goal(db, goal, body.expected_revision, status, body.confirmed)
    if result["revision"] != body.expected_revision:
        record(db, request.state.request_id, f"goal.{status}", "goal", goal.id)
    return result


@router.post("/goals/{goal_id}/complete", response_model=GoalRead)
def complete_goal(goal_id: UUID, body: Confirm, request: Request, db: WriteDb):
    return close(goal_id, body, request, db, "completed")


@router.post("/goals/{goal_id}/cancel", response_model=GoalRead)
def cancel_goal(goal_id: UUID, body: Confirm, request: Request, db: WriteDb):
    return close(goal_id, body, request, db, "canceled")


@router.get("/goals/{goal_id}/tasks", response_model=list[TaskRead])
def list_tasks(goal_id: UUID, request: Request, db: ReadDb, status: TaskStatus | None = None,
               parent_id: UUID | None = None, limit: Limit = 50, offset: Offset = 0):
    get(db, Goal, str(goal_id))
    current = work(request, db)
    query = select(Task).where(Task.goal_id == str(goal_id)).order_by(Task.created_at, Task.id)
    if status:
        query = query.where(Task.status == status)
    if parent_id:
        query = query.where(Task.parent_id == str(parent_id))
    return [current.task_view(task) for task in db.scalars(query.limit(limit).offset(offset))]


def task_audit(db, request, goal, task, event):
    revise(db, goal, goal.revision, GOAL_VERSION)
    record(db, request.state.request_id, f"task.{event}", "task", task.id, goal_id=goal.id)


@router.post("/goals/{goal_id}/tasks", status_code=201, response_model=TaskRead)
def create_task(goal_id: UUID, body: TaskCreate, request: Request, db: WriteDb):
    goal = get(db, Goal, str(goal_id))
    active_goal(goal)
    current = work(request, db)
    before = current.allocation()
    scope = ["task.create", goal.id, goal.revision, body.model_dump(mode="json", exclude={"confirmation_token"})]
    task = current.create(
        goal,
        body.model_dump(exclude={"confirmation_token", "parent_id", "parent_revision", "confirm_parent_conversion"}),
        parent_id=str(body.parent_id) if body.parent_id else None,
        parent_revision=body.parent_revision, confirm_parent_conversion=body.confirm_parent_conversion,
        task_id=str(uuid5(NAMESPACE_URL, fingerprint(scope))),
    )
    current.validate_capacity(before, confirmation=body.confirmation_token, scope=scope)
    task_audit(db, request, goal, task, "created")
    return current.task_view(task)


@router.get("/tasks/{task_id}", response_model=TaskRead)
def read_task(task_id: UUID, request: Request, db: ReadDb):
    return work(request, db).task_view(get(db, Task, str(task_id)))


@router.patch("/tasks/{task_id}", response_model=TaskRead)
def patch_task(task_id: UUID, body: TaskPatch, request: Request, db: WriteDb):
    task = get(db, Task, str(task_id))
    check_revision(task, body.expected_revision, TASK_VERSION)
    current = work(request, db)
    before = current.allocation()
    fields = body.model_dump(exclude_unset=True, exclude={"expected_revision", "confirmation_token"})
    scope = ["task.patch", task.id, body.model_dump(mode="json", exclude_unset=True, exclude={"confirmation_token"})]
    current.patch(task, fields)
    current.validate_capacity(before, confirmation=body.confirmation_token, scope=scope)
    if task.revision != body.expected_revision:
        task_audit(db, request, current.goals[task.goal_id], task, "updated")
    return current.task_view(task)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: UUID, expected_revision: VersionQuery, request: Request, db: WriteDb):
    task = get(db, Task, str(task_id))
    check_revision(task, expected_revision, TASK_VERSION)
    current = work(request, db)
    current.delete(task)
    task_audit(db, request, current.goals[task.goal_id], task, "deleted")
    return Response(status_code=204)


def transition(task_id, expected, request, db, status, *, confirmed=False, reason=None):
    task = get(db, Task, str(task_id))
    check_revision(task, expected, TASK_VERSION)
    current = work(request, db)
    current.transition(task, status, confirmed=confirmed, reason=reason)
    if task.revision != expected:
        task_audit(db, request, current.goals[task.goal_id], task, status)
    return current.task_view(task)


@router.post("/tasks/{task_id}/complete", response_model=TaskRead)
def complete_task(task_id: UUID, body: Confirm, request: Request, db: WriteDb):
    return transition(task_id, body.expected_revision, request, db, "done", confirmed=body.confirmed)


@router.post("/tasks/{task_id}/cancel", response_model=TaskRead)
def cancel_task(task_id: UUID, body: Confirm, request: Request, db: WriteDb):
    return transition(task_id, body.expected_revision, request, db, "canceled", confirmed=body.confirmed)


@router.post("/tasks/{task_id}/block", response_model=TaskRead)
def block_task(task_id: UUID, body: Block, request: Request, db: WriteDb):
    return transition(task_id, body.expected_revision, request, db, "blocked", reason=body.blocked_reason)


@router.get("/goals/{goal_id}/progress", response_model=ProgressRead)
def goal_progress(goal_id: UUID, request: Request, db: ReadDb):
    return work(request, db).progress(goal=get(db, Goal, str(goal_id)))


@router.get("/tasks/{task_id}/progress", response_model=ProgressRead)
def task_progress(task_id: UUID, request: Request, db: ReadDb):
    return work(request, db).progress(task=get(db, Task, str(task_id)))
