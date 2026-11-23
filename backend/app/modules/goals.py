from sqlalchemy import func, select

from app.core.clock import utc_now
from app.db import check_revision, revise
from app.db.models import Task
from app.modules.capacity import ACTIVE
from app.modules.work import GOAL_VERSION, active_goal, require_confirmation, row_view


def goal_view(session, goal):
    remaining = None
    if goal.status == "completed":
        remaining = session.scalar(
            select(func.count()).select_from(Task).where(Task.goal_id == goal.id, Task.status.in_(ACTIVE))
        )
    return row_view(goal) | {"remaining_unfinished_tasks": remaining}


def edit_goal(session, goal, expected, fields):
    check_revision(goal, expected, GOAL_VERSION)
    active_goal(goal)
    changes = {key: value for key, value in fields.items() if getattr(goal, key) != value}
    if changes:
        revise(session, goal, expected, GOAL_VERSION, **changes)
    return goal_view(session, goal)


def close_goal(session, goal, expected, status, confirmed):
    check_revision(goal, expected, GOAL_VERSION)
    if goal.status != status:
        active_goal(goal)
        if status == "completed":
            require_confirmation(confirmed)
        revise(session, goal, expected, GOAL_VERSION, status=status, closed_at=utc_now())
    return goal_view(session, goal)
