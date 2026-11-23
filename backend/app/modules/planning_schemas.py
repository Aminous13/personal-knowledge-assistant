from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


Text = Annotated[str, StringConstraints(max_length=2000)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
TempRef = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,63}$")]
Minutes = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]
RevisionNumber = Annotated[int, Field(strict=True, ge=1)]
Priority = Literal["urgent", "high", "normal", "low"]
Mode = Literal["decompose", "schedule", "replan"]
Generation = Literal["pending", "running", "succeeded", "failed", "interrupted", "canceled"]


def _iso_date(value):
    if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
        raise ValueError("需要 YYYY-MM-DD 日期。")
    return value


IsoDate = Annotated[date, BeforeValidator(_iso_date)]


class NewProposal(Contract):
    goal_id: UUID
    mode: Mode
    planning_note: Text | None = None


class ExpectedRevision(Contract):
    expected_revision: RevisionNumber


class Decision(Contract):
    item_id: UUID
    decision: Literal["accept", "reject", "modified_accept"]
    changes: dict | None = None

    @model_validator(mode="after")
    def require_modified_candidate(self):
        if (self.changes is not None) != (self.decision == "modified_accept"):
            raise ValueError("修改后接受须提交完整候选内容。")
        return self


class Application(ExpectedRevision):
    decisions: list[Decision] = Field(min_length=1, max_length=100)
    parent_confirmations: dict[UUID, RevisionNumber] = Field(default_factory=dict)


class CreateChanges(Contract):
    title: Title
    description: Text | None = None
    priority: Priority = "normal"
    estimated_minutes: Minutes | None = None
    start_date: IsoDate | None = None
    due_date: IsoDate | None = None
    parent_task_id: UUID | None = None
    parent_temporary_ref: TempRef | None = None

    @model_validator(mode="after")
    def unique_parent(self):
        if self.parent_task_id and self.parent_temporary_ref:
            raise ValueError("父任务引用必须唯一。")
        return self


class UpdateChanges(Contract):
    title: Title | None = None
    description: Text | None = None
    priority: Priority | None = None
    estimated_minutes: Minutes | None = None

    @model_validator(mode="after")
    def check_patch(self):
        if not self.model_fields_set:
            raise ValueError("更新须指定字段。")
        for field in self.model_fields_set.intersection({"title", "priority"}):
            if getattr(self, field) is None:
                raise ValueError("标题和优先级不可为空。")
        return self


class RescheduleChanges(Contract):
    start_date: IsoDate | None = None
    due_date: IsoDate | None = None

    @model_validator(mode="after")
    def check_patch(self):
        if not self.model_fields_set:
            raise ValueError("排期须指定开始或截止日期。")
        return self


class CancelChanges(Contract):
    pass


class CreateItem(Contract):
    operation: Literal["create"]
    temporary_ref: TempRef
    changes: CreateChanges


class UpdateItem(Contract):
    operation: Literal["update"]
    target_task_id: UUID
    changes: UpdateChanges


class RescheduleItem(Contract):
    operation: Literal["reschedule"]
    target_task_id: UUID
    changes: RescheduleChanges


class CancelItem(Contract):
    operation: Literal["cancel"]
    target_task_id: UUID
    changes: CancelChanges


class GeneratedPlan(Contract):
    summary: Text | None
    goal_suggestion: Text | None
    items: list[CreateItem | UpdateItem | RescheduleItem | CancelItem] = Field(max_length=100)


CHANGES = {"create": CreateChanges, "update": UpdateChanges,
           "reschedule": RescheduleChanges, "cancel": CancelChanges}
