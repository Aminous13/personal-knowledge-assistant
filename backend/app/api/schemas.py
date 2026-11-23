from datetime import date, datetime
import re
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, field_validator, model_validator


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(max_length=2000)]
ProgressValue = Annotated[int, Field(strict=True, ge=0, le=100)]
Minutes = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
Revision = Annotated[int, Field(strict=True, ge=1)]
DayMinutes = Annotated[int, Field(strict=True, ge=0, le=1440)]
GoalStatus = Literal["active", "completed", "canceled"]
TaskStatus = Literal["todo", "in_progress", "blocked", "done", "canceled"]
Priority = Literal["low", "normal", "high", "urgent"]
PriorityMode = Literal["auto", "manual"]


def iso_date(value):
    if type(value) is date or (isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)):
        return value
    raise ValueError("日期须采用 YYYY-MM-DD。")


ISODate = Annotated[date, BeforeValidator(iso_date)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Version(Input):
    expected_revision: Revision


class Confirm(Version):
    confirmed: bool = Field(default=False, strict=True)


class CapacityChange(Input):
    confirmation_token: Annotated[str, Field(max_length=256)] | None = None


class GoalCreate(Input):
    title: Title
    description: Description | None = None
    success_criteria: Description | None = None
    deadline: ISODate | None = None
    manual_progress: ProgressValue | None = None


class GoalPatch(GoalCreate, Version):
    title: Title = Field(default_factory=lambda: "")


class GoalRead(GoalCreate):
    id: UUID
    status: GoalStatus
    revision: int
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None
    remaining_unfinished_tasks: int | None = None


class TaskFields(Input):
    description: Description | None = None
    priority: Priority = "normal"
    priority_mode: PriorityMode = "auto"
    estimated_minutes: Minutes | None = None
    start_date: ISODate | None = None
    due_date: ISODate | None = None
    date_locked: bool = Field(default=False, strict=True)
    delay_reason: Description | None = None


class TaskCreate(TaskFields, CapacityChange):
    title: Title
    parent_id: UUID | None = None
    parent_revision: Revision | None = None
    confirm_parent_conversion: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def parent_fields(self):
        if (self.parent_id is None) != (self.parent_revision is None):
            raise ValueError("parent_id 和 parent_revision 必须同时提供。")
        return self


class TaskPatch(TaskFields, Version, CapacityChange):
    title: Title = Field(default_factory=lambda: "")
    status: Literal["in_progress"] = Field(default="in_progress")
    manual_progress: ProgressValue | None = None


class Block(Version):
    blocked_reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ProgressRead(BaseModel):
    percent: float | None
    count_completion_percent: float | None
    effective_leaf_count: int
    done_leaf_count: int
    estimated_minutes_total: int
    default_estimate_leaf_count: int


class TaskRead(TaskFields):
    id: UUID
    goal_id: UUID
    parent_id: UUID | None
    is_parent: bool
    title: str
    status: TaskStatus
    manual_progress: int | None
    blocked_reason: str | None
    revision: int
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    actual_minutes: int | None
    effective_priority: Priority
    deadline_state: Literal["overdue", "due_today", "due_tomorrow", "due_soon"] | None
    effective_estimated_minutes: int | None
    estimate_source: Literal["user", "default"] | None
    exceeds_goal_deadline: bool
    progress: ProgressRead


class Rule(Input):
    weekday: Annotated[int, Field(strict=True, ge=1, le=7)]
    available_minutes: DayMinutes
    enabled: bool = Field(default=True, strict=True)


class RuleRead(Rule):
    id: UUID
    revision: int
    created_at: datetime
    updated_at: datetime


class RulesPut(CapacityChange):
    expected_revision: Annotated[int, Field(strict=True, ge=0)]
    rules: Annotated[list[Rule], Field(max_length=7)]

    @field_validator("rules")
    @classmethod
    def unique_days(cls, rules):
        if len({rule.weekday for rule in rules}) != len(rules):
            raise ValueError("每个星期几只允许一条规则。")
        return rules


class RulesRead(BaseModel):
    revision: int
    rules: list[RuleRead]


class ExceptionPut(CapacityChange):
    expected_revision: Annotated[int, Field(strict=True, ge=0)]
    available_minutes: DayMinutes
    note: Description | None = None


class ExceptionRead(BaseModel):
    id: UUID
    date: date
    available_minutes: DayMinutes
    note: str | None
    revision: int
    created_at: datetime
    updated_at: datetime


class SettingsValues(Input):
    timezone: Annotated[str, StringConstraints(min_length=1, max_length=100)] = "Asia/Shanghai"
    default_estimated_minutes: Minutes = 60
    strong_reminders_enabled: bool = Field(default=True, strict=True)

    @field_validator("timezone")
    @classmethod
    def timezone_exists(cls, value):
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("请输入有效的 IANA 时区。") from None
        return value


class SettingsPatch(SettingsValues, CapacityChange):
    expected_revision: Annotated[int, Field(strict=True, ge=0)]


class SettingsRead(SettingsValues):
    revision: int


class CapacityDay(BaseModel):
    date: date
    available_minutes: int
    allocated_minutes: int
    allocations: dict[UUID, int]


class GapRead(BaseModel):
    task_id: UUID
    missing_minutes: int
    reason: str
    start_date: date
    end_date: date


class CapacityRead(BaseModel):
    days: list[CapacityDay]
    gaps: list[GapRead]
    unscheduled: dict[UUID, int]


class ReminderRead(BaseModel):
    id: str
    task_id: UUID
    title: str
    due_date: date
    local_date: date
    deadline_state: str
