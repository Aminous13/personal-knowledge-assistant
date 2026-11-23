from sqlalchemy import select

from app.db.models import AuditEvent
from app.modules.audit import record
from app.modules.capacity import deadline_state


STRONG = {"overdue", "due_today", "due_tomorrow"}


def current_reminders(work):
    if not work.reminders_enabled:
        return {}
    today = work.today
    result = {}
    for task in work.tasks.values():
        state = deadline_state(task, today, work.active(task))
        if state in STRONG:
            key = f"{task.id}.{task.due_date.isoformat()}.{today.isoformat()}"
            result[key] = {"id": key, "task_id": task.id, "title": task.title, "due_date": task.due_date,
                           "local_date": today, "deadline_state": state}
    return result


def acknowledgments(session, today):
    return set(session.scalars(
        select(AuditEvent.details_json["reminder_id"].as_string()).where(
            AuditEvent.event_type == "reminder.ack",
            AuditEvent.details_json["local_date"].as_string() == today.isoformat(),
        )
    ))


def acknowledge(session, key, reminder, request_id):
    if key not in acknowledgments(session, reminder["local_date"]):
        record(session, request_id, "reminder.ack", "task", reminder["task_id"],
               reminder_id=key, due_date=reminder["due_date"].isoformat(),
               local_date=reminder["local_date"].isoformat())
