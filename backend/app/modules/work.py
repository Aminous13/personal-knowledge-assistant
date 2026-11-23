from dataclasses import asdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select

from app.core.clock import utc_now
from app.core.errors import Problem, conflict
from app.db import check_revision, get, new_id, revise
from app.db.models import AvailabilityException, AvailabilityRule, Goal, PlanningItem, Setting, Task
from app.modules.capacity import ACTIVE, Calendar, allocate, deadline_state, effective_priority, progress_of


DEFAULTS = {"timezone": "Asia/Shanghai", "default_estimated_minutes": 60, "strong_reminders_enabled": True}
TASK_VERSION = "TASK_REVISION_CONFLICT"
GOAL_VERSION = "GOAL_REVISION_CONFLICT"
EDITABLE_FIELDS = {
    "title", "description", "priority", "priority_mode", "estimated_minutes", "start_date",
    "due_date", "date_locked", "manual_progress", "delay_reason",
}


def row_view(row, *, omit=()):
    return {column.key: getattr(row, column.key) for column in type(row).__table__.columns if column.key not in omit}


def active_goal(goal):
    if goal.status != "active":
        raise conflict("GOAL_CLOSED", "终态目标及其任务树为只读。")


def require_confirmation(confirmed):
    if not confirmed:
        raise conflict("CONFIRMATION_REQUIRED", "请明确确认后再提交。")


def dates(values, current=None):
    for key in ("start_date", "due_date"):
        if isinstance(values.get(key), str):
            try:
                values[key] = date.fromisoformat(values[key])
            except ValueError:
                raise Problem(422, "VALIDATION_ERROR", "日期必须是 ISO 日期。") from None
    start = values.get("start_date", current.start_date if current else None)
    due = values.get("due_date", current.due_date if current else None)
    if start and due and start > due:
        raise Problem(422, "VALIDATION_ERROR", "开始日期不能晚于截止日期。")
    return values


class Work:
    """Business operations and derived views over a single database transaction."""

    def __init__(self, session, clock, *, confirmations=None):
        self.session = session
        self.clock = clock
        self.confirmations = confirmations
        self.goals = {goal.id: goal for goal in session.scalars(select(Goal))}
        self.tasks = {task.id: task for task in session.scalars(select(Task))}
        self.refresh_calendar()
        self.versions = self.capacity_versions()

    def refresh_calendar(self):
        self.settings = {row.key: row for row in self.session.scalars(select(Setting))}
        preferences = {**DEFAULTS, **{key: row.value_json for key, row in self.settings.items() if key in DEFAULTS}}
        self.timezone = preferences["timezone"]
        self.default_minutes = preferences["default_estimated_minutes"]
        self.reminders_enabled = preferences["strong_reminders_enabled"]
        self.today = self.clock().astimezone(ZoneInfo(self.timezone)).date()
        self.calendar = Calendar(
            {row.weekday: row.available_minutes for row in self.session.scalars(select(AvailabilityRule)) if row.enabled},
            {row.date: row.available_minutes for row in self.session.scalars(select(AvailabilityException))},
        )

    def capacity_versions(self):
        values = {key: row.revision for key, row in self.settings.items() if key != "strong_reminders_enabled"}
        return {
            "tasks": sorted((task.id, task.revision) for task in self.tasks.values()),
            "goals": sorted((goal.id, goal.revision) for goal in self.goals.values()),
            "settings": values,
            "exceptions": sorted(
                (row.date.isoformat(), row.id, row.revision)
                for row in self.session.scalars(select(AvailabilityException))
            ),
        }

    def children(self, task):
        return [child for child in self.tasks.values() if child.parent_id == task.id]

    def eligible(self, task):
        parent = self.tasks.get(task.parent_id)
        return not task.is_parent and task.status != "canceled" and (parent is None or parent.status != "canceled")

    def active(self, task):
        return self.goals[task.goal_id].status == "active" and task.status in ACTIVE

    def allocation(self):
        selected = (task for task in self.tasks.values() if self.eligible(task) and self.active(task))
        return allocate(selected, self.calendar, self.today, self.default_minutes)

    def validate_capacity(self, before, *, ai=False, scheduled=(), confirmation=None, scope=None):
        after = self.allocation()
        selected = set(scheduled)
        introduced = [
            gap for key, gap in after.gaps.items()
            if key in selected or key not in before.gaps or gap.missing_minutes > before.gaps[key].missing_minutes
        ]
        if not introduced:
            return after
        details = jsonable_encoder([asdict(gap) for gap in introduced])
        if not ai and self.confirmations is not None:
            payload = [scope, self.today.isoformat(), self.versions, details]
            if self.confirmations.valid(confirmation, payload):
                return after
            raise conflict("CAPACITY_EXCEEDED", "操作会新增或扩大容量缺口。", gaps=details,
                           confirmation_token=self.confirmations.issue(payload))
        raise conflict("CAPACITY_EXCEEDED", "操作会新增或扩大容量缺口。", gaps=details)

    def create(self, goal, values, *, parent_id=None, parent_revision=None,
               confirm_parent_conversion=False, task_id=None):
        active_goal(goal)
        parent = None
        if parent_id is not None:
            if parent_id == task_id:
                raise conflict("TASK_CYCLE_DETECTED", "任务不能作为自己的父任务。")
            parent = get(self.session, Task, parent_id)
            if parent.goal_id != goal.id:
                raise conflict("TASK_PARENT_GOAL_MISMATCH", "父子任务必须属于同一目标。")
            if parent.parent_id is not None:
                raise conflict("TASK_DEPTH_EXCEEDED", "任务最多两级。")
            check_revision(parent, parent_revision, TASK_VERSION)
            if parent.status not in ACTIVE:
                raise conflict("INVALID_STATE_TRANSITION", "终态任务不能新增子任务。")
            if not parent.is_parent and progress_of(parent) > 0:
                require_confirmation(confirm_parent_conversion)
        task = Task(id=task_id or new_id(), goal_id=goal.id, parent_id=parent_id, **dates(dict(values)))
        if parent is not None:
            revise(self.session, parent, parent.revision, TASK_VERSION, is_parent=True)
        self.session.add(task)
        self.session.flush()
        self.tasks[task.id] = task
        return task

    def assert_editable(self, task):
        active_goal(self.goals[task.goal_id])
        parent = self.tasks.get(task.parent_id)
        if parent is not None and parent.status not in ACTIVE:
            raise conflict("INVALID_STATE_TRANSITION", "终态父任务下的子任务为只读。")

    def bump_parent(self, task):
        if task.parent_id is not None:
            parent = self.tasks[task.parent_id]
            revise(self.session, parent, parent.revision, TASK_VERSION)

    def patch(self, task, values):
        self.assert_editable(task)
        if task.status not in ACTIVE:
            raise conflict("INVALID_STATE_TRANSITION", "终态任务不可编辑。")
        data = dict(values)
        new_status = data.pop("status", task.status)
        if set(data) - EDITABLE_FIELDS:
            raise Problem(422, "VALIDATION_ERROR", "包含不可编辑的任务字段。")
        if new_status != task.status:
            if new_status != "in_progress":
                raise conflict("INVALID_STATE_TRANSITION", "请使用对应的任务状态操作。")
            data.update(status="in_progress", blocked_reason=None)
        if "manual_progress" in data and (task.is_parent or new_status != "in_progress"):
            raise conflict("INVALID_STATE_TRANSITION", "只有进行中的叶子任务可填写手动进度。")
        data = {key: value for key, value in dates(data, task).items() if getattr(task, key) != value}
        if data:
            revise(self.session, task, task.revision, TASK_VERSION, **data)
            self.bump_parent(task)

    def transition(self, task, status, *, confirmed=False, reason=None):
        self.assert_editable(task)
        if task.status == status and (status != "blocked" or task.blocked_reason == reason):
            return
        if task.status not in ACTIVE:
            raise conflict("INVALID_STATE_TRANSITION", "终态任务不可改变状态。")
        children = [child for child in self.children(task) if child.status != "canceled"]
        if status == "done":
            require_confirmation(confirmed)
            if task.is_parent and (not children or any(child.status != "done" for child in children)):
                raise conflict("INVALID_STATE_TRANSITION", "父任务需要至少一个未取消子任务，且这些子任务全部完成。")
        if status == "canceled" and any(child.status in ACTIVE for child in children):
            raise conflict("INVALID_STATE_TRANSITION", "请先处理未结束的子任务。")
        if status == "blocked" and not (reason and reason.strip()):
            raise Problem(422, "VALIDATION_ERROR", "阻塞任务需要说明原因。")
        revise(self.session, task, task.revision, TASK_VERSION, status=status,
               completed_at=utc_now() if status == "done" else None,
               blocked_reason=reason if status == "blocked" else task.blocked_reason)
        self.bump_parent(task)

    def delete(self, task):
        self.assert_editable(task)
        if self.children(task):
            raise conflict("TASK_HAS_CHILDREN", "请先处理并删除子任务。")
        if self.session.scalar(select(PlanningItem.id).where(PlanningItem.target_task_id == task.id).limit(1)):
            raise conflict("TASK_REFERENCED", "规划草案仍引用此任务。")
        self.bump_parent(task)
        del self.tasks[task.id]
        self.session.delete(task)
        self.session.flush()

    def progress(self, *, goal=None, task=None):
        scope = self.children(task) if task and task.is_parent else [task] if task else self.tasks.values()
        leaves = [row for row in scope if self.eligible(row) and (goal is None or row.goal_id == goal.id)]
        total = sum(row.estimated_minutes or self.default_minutes for row in leaves)
        weighted = sum((row.estimated_minutes or self.default_minutes) * progress_of(row) for row in leaves)
        done = sum(row.status == "done" for row in leaves)

        def percent(numerator, denominator):
            if denominator:
                return float((Decimal(numerator) / denominator).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            return None

        return {
            "percent": percent(weighted, total), "count_completion_percent": percent(done * 100, len(leaves)),
            "effective_leaf_count": len(leaves), "done_leaf_count": done, "estimated_minutes_total": total,
            "default_estimate_leaf_count": sum(row.estimated_minutes is None for row in leaves),
        }

    def task_view(self, task):
        goal = self.goals[task.goal_id]
        active = self.active(task)
        dates_present = [day for day in (task.start_date, task.due_date) if day is not None]
        return row_view(task) | {
            "effective_priority": effective_priority(task, self.today, active),
            "deadline_state": deadline_state(task, self.today, active),
            "effective_estimated_minutes": None if task.is_parent else task.estimated_minutes or self.default_minutes,
            "estimate_source": None if task.is_parent else "user" if task.estimated_minutes else "default",
            "exceeds_goal_deadline": bool(goal.deadline and any(day > goal.deadline for day in dates_present)),
            "progress": self.progress(task=task),
        }
