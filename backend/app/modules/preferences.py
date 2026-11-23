from dataclasses import asdict
from datetime import timedelta

from sqlalchemy import select

from app.core.errors import Problem, conflict
from app.db import check_revision, revise
from app.db.models import AvailabilityException, AvailabilityRule, Setting
from app.modules.work import DEFAULTS, row_view


RULES_KEY = "_availability_revision"
SETTINGS_KEY = "_settings_revision"


def version(row, expected):
    if row is None and expected != 0:
        raise conflict("REVISION_CONFLICT", "资源尚未配置。", current_revision=0)
    if row is not None:
        check_revision(row, expected, "REVISION_CONFLICT")


def set_value(db, key, value):
    row = db.get(Setting, key)
    if row is None:
        row = Setting(key=key, value_json=value)
        db.add(row)
        db.flush()
    elif row.value_json != value:
        revise(db, row, row.revision, "REVISION_CONFLICT", value_json=value)
    return row


def bump(db, key, expected):
    version(db.get(Setting, key), expected)
    set_value(db, key, expected + 1)


def preferences(db):
    items = {row.key: row for row in db.scalars(select(Setting))}
    revision = items[SETTINGS_KEY].revision if SETTINGS_KEY in items else 0
    return {"revision": revision, **{key: items[key].value_json if key in items else val for key, val in DEFAULTS.items()}}


def rules_view(db):
    revision = db.get(Setting, RULES_KEY)
    return {
        "revision": revision.revision if revision else 0,
        "rules": [row_view(row) for row in db.scalars(select(AvailabilityRule).order_by(AvailabilityRule.weekday))],
    }


def replace_rules(db, expected, items):
    bump(db, RULES_KEY, expected)
    current = {row.weekday: row for row in db.scalars(select(AvailabilityRule))}
    for item in items:
        row = current.pop(item.weekday, None)
        fields = item.model_dump()
        if row is None:
            db.add(AvailabilityRule(**fields))
        elif row.available_minutes != item.available_minutes or row.enabled != item.enabled:
            revise(db, row, row.revision, "REVISION_CONFLICT", **fields)
    for removed in current.values():
        db.delete(removed)


def exception(db, day):
    return db.scalar(select(AvailabilityException).where(AvailabilityException.date == day))


def set_exception(db, day, expected, minutes, note):
    row = exception(db, day)
    version(row, expected)
    if row is None:
        row = AvailabilityException(date=day, available_minutes=minutes, note=note)
        db.add(row)
        db.flush()
    elif (row.available_minutes, row.note) != (minutes, note):
        revise(db, row, expected, "REVISION_CONFLICT", available_minutes=minutes, note=note)
    return row


def capacity_view(current, first, last):
    if last < first or (last - first).days > 365:
        raise Problem(422, "VALIDATION_ERROR", "容量查询日期范围须为 1–366 天。")
    allocation = current.allocation()
    daily = []
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        items = allocation.allocations.get(day, {})
        daily.append({"date": day, "available_minutes": current.calendar.day_capacity(day),
                      "allocated_minutes": sum(items.values()), "allocations": items})
    return {
        "days": daily, "unscheduled": allocation.unscheduled,
        "gaps": [asdict(gap) for gap in allocation.gaps.values() if gap.start_date <= last and gap.end_date >= first],
    }
