from datetime import date
from uuid import uuid4

from sqlalchemy import (
    Boolean, CheckConstraint, Date, ForeignKey, ForeignKeyConstraint, Index, Integer,
    JSON, String, Text, UniqueConstraint, text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.clock import utc_now


def new_id() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class Identity:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)


class Timestamps:
    created_at: Mapped[str] = mapped_column(String(32), default=utc_now)
    updated_at: Mapped[str] = mapped_column(String(32), default=utc_now)


class Revision:
    revision: Mapped[int] = mapped_column(Integer, CheckConstraint("revision >= 1"), server_default="1")


class Goal(Identity, Timestamps, Revision, Base):
    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint("status IN ('active','completed','canceled')"),
        CheckConstraint("(status = 'active') = (closed_at IS NULL)"),
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 200"),
        CheckConstraint("manual_progress BETWEEN 0 AND 100"),
        Index("ix_goals_status_deadline", "status", "deadline", "id"),
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    success_criteria: Mapped[str | None] = mapped_column(Text)
    deadline: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(server_default="active")
    manual_progress: Mapped[int | None]
    closed_at: Mapped[str | None] = mapped_column(String(32))


class Task(Identity, Timestamps, Revision, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("id", "goal_id", name="uq_tasks_id_goal"),
        ForeignKeyConstraint(["parent_id", "goal_id"], ["tasks.id", "tasks.goal_id"], name="fk_tasks_parent_goal"),
        CheckConstraint("parent_id <> id"),
        CheckConstraint("NOT is_parent OR parent_id IS NULL"),
        CheckConstraint("status IN ('todo','in_progress','blocked','done','canceled')"),
        CheckConstraint("priority IN ('low','normal','high','urgent')"),
        CheckConstraint("priority_mode IN ('auto','manual')"),
        CheckConstraint("(status = 'done') = (completed_at IS NOT NULL)"),
        CheckConstraint("status <> 'blocked' OR length(trim(coalesce(blocked_reason, ''))) > 0"),
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 200"),
        CheckConstraint("estimated_minutes > 0"),
        CheckConstraint("actual_minutes >= 0"),
        CheckConstraint("manual_progress BETWEEN 0 AND 100"),
        CheckConstraint("start_date <= due_date"),
        Index("ix_tasks_goal_parent", "goal_id", "parent_id", "id"),
        Index("ix_tasks_status_due", "status", "due_date", "id"),
    )
    goal_id: Mapped[str] = mapped_column(ForeignKey("goals.id"))
    parent_id: Mapped[str | None] = mapped_column(String(36))
    is_parent: Mapped[bool] = mapped_column(Boolean(create_constraint=True), server_default=text("0"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(server_default="todo")
    priority: Mapped[str] = mapped_column(server_default="normal")
    priority_mode: Mapped[str] = mapped_column(server_default="auto")
    estimated_minutes: Mapped[int | None]
    actual_minutes: Mapped[int | None]
    start_date: Mapped[date | None]
    due_date: Mapped[date | None]
    date_locked: Mapped[bool] = mapped_column(Boolean(create_constraint=True), server_default=text("0"))
    manual_progress: Mapped[int | None]
    blocked_reason: Mapped[str | None] = mapped_column(Text)
    delay_reason: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[str | None] = mapped_column(String(32))


class AvailabilityRule(Identity, Timestamps, Revision, Base):
    __tablename__ = "availability_rules"
    weekday: Mapped[int] = mapped_column(CheckConstraint("weekday BETWEEN 1 AND 7"), unique=True)
    available_minutes: Mapped[int] = mapped_column(CheckConstraint("available_minutes BETWEEN 0 AND 1440"))
    enabled: Mapped[bool] = mapped_column(Boolean(create_constraint=True), server_default=text("1"))


class AvailabilityException(Identity, Timestamps, Revision, Base):
    __tablename__ = "availability_exceptions"
    date: Mapped[date] = mapped_column(Date, unique=True)
    available_minutes: Mapped[int] = mapped_column(CheckConstraint("available_minutes BETWEEN 0 AND 1440"))
    note: Mapped[str | None] = mapped_column(Text)


class Proposal(Identity, Timestamps, Revision, Base):
    __tablename__ = "planning_proposals"
    __table_args__ = (
        CheckConstraint("mode IN ('decompose','schedule','replan')"),
        CheckConstraint("generation_status IN ('pending','running','succeeded','failed','interrupted','canceled')"),
        CheckConstraint("review_status IN ('draft','applied','discarded')"),
        CheckConstraint("(generation_status = 'succeeded') = (review_status IS NOT NULL)"),
        CheckConstraint("generation_status <> 'running' OR attempt_id IS NOT NULL"),
        CheckConstraint("attempt_count >= 0"),
        Index("ix_proposals_queue", "generation_status", "created_at", "id"),
        Index("ix_proposals_goal", "goal_id", "created_at", "id"),
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    request_fingerprint: Mapped[str] = mapped_column(String(64))
    goal_id: Mapped[str] = mapped_column(ForeignKey("goals.id"))
    mode: Mapped[str]
    planning_note: Mapped[str | None] = mapped_column(Text)
    generation_status: Mapped[str] = mapped_column(server_default="pending")
    review_status: Mapped[str | None]
    attempt_id: Mapped[str | None]
    attempt_count: Mapped[int] = mapped_column(server_default="0")
    retry_of_proposal_id: Mapped[str | None] = mapped_column(ForeignKey("planning_proposals.id"))
    claimed_at: Mapped[str | None]
    started_at: Mapped[str | None]
    finished_at: Mapped[str | None]
    last_error_code: Mapped[str | None]
    last_error_summary: Mapped[str | None]
    model_provider: Mapped[str | None]
    model_name: Mapped[str | None]
    prompt_version: Mapped[str | None]
    request_snapshot: Mapped[dict] = mapped_column(JSON)
    result_summary: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    usage_json: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class PlanningItem(Identity, Timestamps, Base):
    __tablename__ = "planning_items"
    __table_args__ = (
        UniqueConstraint("proposal_id", "sequence"),
        UniqueConstraint("proposal_id", "temporary_ref"),
        ForeignKeyConstraint(
            ["proposal_id", "parent_temporary_ref"],
            ["planning_items.proposal_id", "planning_items.temporary_ref"],
            deferrable=True, initially="DEFERRED",
        ),
        CheckConstraint("sequence >= 0"),
        CheckConstraint("operation IN ('create','update','reschedule','cancel')"),
        CheckConstraint("(operation = 'create') = (temporary_ref IS NOT NULL)"),
        CheckConstraint("(operation <> 'create') = (target_task_id IS NOT NULL)"),
        CheckConstraint("(operation <> 'create') = (base_revision IS NOT NULL)"),
        CheckConstraint("base_revision >= 1"),
        CheckConstraint("operation = 'create' OR parent_temporary_ref IS NULL"),
        CheckConstraint("review_decision IN ('accept','reject','modified_accept')"),
        Index("ix_items_target_task", "target_task_id"),
    )
    proposal_id: Mapped[str] = mapped_column(ForeignKey("planning_proposals.id"))
    sequence: Mapped[int]
    operation: Mapped[str]
    target_task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id"))
    temporary_ref: Mapped[str | None]
    parent_temporary_ref: Mapped[str | None]
    base_revision: Mapped[int | None]
    proposed_changes: Mapped[dict] = mapped_column(JSON)
    review_decision: Mapped[str | None]
    reviewed_changes: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class PlanningApplication(Identity, Base):
    __tablename__ = "planning_applications"
    proposal_id: Mapped[str] = mapped_column(ForeignKey("planning_proposals.id"), unique=True)
    application_idempotency_key: Mapped[str] = mapped_column(String(128))
    request_fingerprint: Mapped[str] = mapped_column(String(64))
    accepted_item_ids: Mapped[list[str]] = mapped_column(JSON)
    applied_at: Mapped[str] = mapped_column(default=utc_now)
    result_summary: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(default=utc_now)


class Setting(Revision, Base):
    __tablename__ = "user_settings"
    key: Mapped[str] = mapped_column(String(48), primary_key=True)
    value_json: Mapped[object] = mapped_column(JSON(none_as_null=True), nullable=False)
    updated_at: Mapped[str] = mapped_column(default=utc_now)


class ModelConnection(Identity, Timestamps, Revision, Base):
    __tablename__ = "model_connections"
    __table_args__ = (
        CheckConstraint("provider = 'bailian'"),
        CheckConstraint("length(trim(model_name)) BETWEEN 1 AND 128"),
        Index("uq_active_connection", "is_active", sqlite_where=text("is_active = 1"), unique=True),
    )
    provider: Mapped[str] = mapped_column(server_default="bailian")
    model_name: Mapped[str] = mapped_column(String(128))
    credential_reference: Mapped[str | None] = mapped_column(String(128))
    is_active: Mapped[bool] = mapped_column(Boolean(create_constraint=True), server_default=text("1"))


class AuditEvent(Identity, Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_entity", "entity_type", "entity_id", "created_at"),
        Index("ix_audit_request", "request_id"),
        Index(
            "uq_reminder_ack", "event_type", "entity_id", text("json_extract(details_json, '$.due_date')"),
            text("json_extract(details_json, '$.local_date')"), sqlite_where=text("event_type = 'reminder.ack'"),
            unique=True,
        ),
    )
    event_type: Mapped[str]
    entity_type: Mapped[str]
    entity_id: Mapped[str | None]
    request_id: Mapped[str]
    actor: Mapped[str]
    details_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(default=utc_now)
