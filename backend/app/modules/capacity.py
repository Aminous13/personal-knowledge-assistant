from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta


ACTIVE = frozenset(("todo", "in_progress", "blocked"))
PRIORITY = {"low": 0, "normal": 1, "high": 2, "urgent": 3}
DAY = timedelta(days=1)


def progress_of(task):
    if task.status == "done":
        return 100
    return (task.manual_progress or 0) if task.status in ("in_progress", "blocked") else 0


def deadline_state(task, today, active=True):
    if not active or task.due_date is None:
        return None
    days = (task.due_date - today).days
    if days < 0:
        return "overdue"
    if days == 0:
        return "due_today"
    if days == 1:
        return "due_tomorrow"
    return "due_soon" if days <= 3 else None


def effective_priority(task, today, active=True):
    state = deadline_state(task, today, active)
    if task.priority_mode == "manual" or state is None:
        return task.priority
    minimum = "high" if state == "due_soon" else "urgent"
    return max(task.priority, minimum, key=PRIORITY.__getitem__)


@dataclass(frozen=True)
class Calendar:
    rules: dict[int, int]
    exceptions: dict[date, int]

    def day_capacity(self, day):
        return self.exceptions.get(day, self.rules.get(day.isoweekday(), 0))

    def days(self, first, last):
        if not any(self.rules.values()):
            yield from sorted(day for day, capacity in self.exceptions.items() if capacity and first <= day <= last)
            return
        cursor = first
        while cursor <= last:
            if self.day_capacity(cursor):
                yield cursor
            if cursor == last:
                break
            cursor += DAY


@dataclass(frozen=True)
class Gap:
    task_id: str
    missing_minutes: int
    reason: str
    start_date: date
    end_date: date


@dataclass(frozen=True)
class Allocation:
    allocations: dict[date, dict[str, int]]
    gaps: dict[str, Gap]
    unscheduled: dict[str, int]


def allocate(tasks, calendar, today, default_minutes):
    allocations = defaultdict(dict)
    used = defaultdict(int)
    gaps = {}
    unscheduled = {}
    ordered = sorted(
        tasks, key=lambda task: (task.due_date is None, task.due_date or date.max,
                                -PRIORITY[effective_priority(task, today)], task.id),
    )
    for task in ordered:
        estimate = task.estimated_minutes or default_minutes
        remaining = (estimate * (100 - progress_of(task)) + 99) // 100
        if not remaining:
            continue
        if task.start_date is None and task.due_date is None:
            unscheduled[task.id] = remaining
            continue
        last = task.due_date or task.start_date
        first = max(today, task.start_date or today)
        if first > last:
            gaps[task.id] = Gap(task.id, remaining, "delayed", task.start_date or last, last)
            continue
        for day in calendar.days(first, last):
            minutes = min(calendar.day_capacity(day) - used[day], remaining)
            if minutes:
                allocations[day][task.id] = minutes
                used[day] += minutes
                remaining -= minutes
            if not remaining:
                break
        if remaining:
            gaps[task.id] = Gap(task.id, remaining, "insufficient_capacity", first, last)
    return Allocation(dict(allocations), gaps, unscheduled)
