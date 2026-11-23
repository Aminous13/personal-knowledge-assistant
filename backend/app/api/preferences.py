from fastapi import APIRouter, Request, Response
from sqlalchemy import select

from app.api.dependencies import ReadDb, WriteDb, work
from app.api.goals import TokenQuery, VersionQuery
from app.api.schemas import CapacityRead, ExceptionPut, ExceptionRead, ISODate, ReminderRead, RulesPut, RulesRead, SettingsPatch, SettingsRead
from app.core.errors import Problem
from app.db.models import AvailabilityException
from app.modules.audit import record
from app.modules.preferences import (
    SETTINGS_KEY, bump, capacity_view, exception, preferences, replace_rules, rules_view,
    set_exception, set_value, version,
)
from app.modules.reminders import acknowledge, acknowledgments, current_reminders
from app.modules.work import row_view


router = APIRouter()


@router.get("/availability/rules", response_model=RulesRead)
def read_rules(db: ReadDb):
    return rules_view(db)


@router.put("/availability/rules", response_model=RulesRead)
def put_rules(body: RulesPut, request: Request, db: WriteDb):
    current = work(request, db)
    before = current.allocation()
    replace_rules(db, body.expected_revision, body.rules)
    current.refresh_calendar()
    payload = body.model_dump(mode="json", exclude={"confirmation_token"})
    payload["rules"].sort(key=lambda item: item["weekday"])
    current.validate_capacity(before, confirmation=body.confirmation_token, scope=["rules.put", payload])
    record(db, request.state.request_id, "availability.rules_updated", "availability", None)
    return rules_view(db)


@router.get("/availability/exceptions", response_model=list[ExceptionRead])
def read_exceptions(db: ReadDb):
    return [row_view(row) for row in db.scalars(select(AvailabilityException).order_by(AvailabilityException.date))]


@router.put("/availability/exceptions/{day}", response_model=ExceptionRead)
def put_exception(day: ISODate, body: ExceptionPut, request: Request, db: WriteDb):
    current = work(request, db)
    before = current.allocation()
    row = set_exception(db, day, body.expected_revision, body.available_minutes, body.note)
    current.refresh_calendar()
    payload = body.model_dump(mode="json", exclude={"confirmation_token"})
    current.validate_capacity(before, confirmation=body.confirmation_token,
                              scope=["exception.put", day.isoformat(), payload])
    record(db, request.state.request_id, "availability.exception_updated", "availability", row.id)
    return row_view(row)


@router.delete("/availability/exceptions/{day}", status_code=204)
def delete_exception(day: ISODate, expected_revision: VersionQuery, request: Request, db: WriteDb,
                     confirmation_token: TokenQuery = None):
    row = exception(db, day)
    if row is None:
        raise Problem(404, "RESOURCE_NOT_FOUND", "日期例外不存在。")
    version(row, expected_revision)
    current = work(request, db)
    before = current.allocation()
    db.delete(row)
    current.refresh_calendar()
    current.validate_capacity(before, confirmation=confirmation_token,
                              scope=["exception.delete", day.isoformat(), expected_revision])
    record(db, request.state.request_id, "availability.exception_deleted", "availability", row.id)
    return Response(status_code=204)


@router.get("/availability/capacity", response_model=CapacityRead)
def get_capacity(start_date: ISODate, end_date: ISODate, request: Request, db: ReadDb):
    return capacity_view(work(request, db), start_date, end_date)


@router.get("/settings", response_model=SettingsRead)
def get_settings(db: ReadDb):
    return preferences(db)


@router.patch("/settings", response_model=SettingsRead)
def patch_settings(body: SettingsPatch, request: Request, db: WriteDb):
    current = work(request, db)
    before = current.allocation()
    values = body.model_dump(exclude_unset=True, exclude={"expected_revision", "confirmation_token"})
    bump(db, SETTINGS_KEY, body.expected_revision)
    for key, value in values.items():
        set_value(db, key, value)
    current.refresh_calendar()
    current.validate_capacity(before, confirmation=body.confirmation_token,
                              scope=["settings.patch", body.expected_revision, values])
    record(db, request.state.request_id, "settings.updated", "settings", None, keys=sorted(values))
    return preferences(db)


@router.get("/reminders", response_model=list[ReminderRead])
def get_reminders(request: Request, db: ReadDb):
    current = work(request, db)
    acknowledged = acknowledgments(db, current.today)
    reminders = current_reminders(current)
    return [item for key, item in sorted(reminders.items()) if key not in acknowledged]


@router.post("/reminders/{reminder_id}/acknowledge", status_code=204)
def acknowledge_reminder(reminder_id: str, request: Request, db: WriteDb):
    current = work(request, db)
    reminder = current_reminders(current).get(reminder_id)
    if reminder is None:
        raise Problem(404, "RESOURCE_NOT_FOUND", "当前提醒不存在。")
    acknowledge(db, reminder_id, reminder, request.state.request_id)
    return Response(status_code=204)
