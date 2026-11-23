from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.api.dependencies import ReadDb, WriteDb
from app.db import get
from app.db.models import Proposal
from app.modules.planning import apply_review, end_proposal, enqueue, proposal_view
from app.modules.planning_schemas import Application, ExpectedRevision, Generation, Mode, NewProposal


router = APIRouter(prefix="/planning/proposals", tags=["planning"])
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=128, pattern=r"^\S+$")]


class ProposalSummary(BaseModel):
    id: UUID
    goal_id: UUID
    mode: Mode
    planning_note: str | None
    generation_status: Generation
    review_status: Literal["draft", "applied", "discarded"] | None
    revision: int
    attempt_count: int
    retry_of_proposal_id: UUID | None
    created_at: str
    updated_at: str
    started_at: str | None
    finished_at: str | None
    last_error_code: str | None
    last_error_summary: str | None
    model_provider: str
    model_name: str
    prompt_version: str
    result_summary: dict | None
    usage_json: dict | None


class DraftItem(BaseModel):
    id: UUID
    sequence: int
    operation: Literal["create", "update", "reschedule", "cancel"]
    target_task_id: UUID | None
    temporary_ref: str | None
    parent_temporary_ref: str | None
    base_revision: int | None
    proposed_changes: dict
    review_decision: Literal["accept", "reject", "modified_accept"] | None
    reviewed_changes: dict | None


class ProposalDetail(ProposalSummary):
    items: list[DraftItem]


class Applied(BaseModel):
    id: UUID
    proposal_id: UUID
    revision: int
    accepted_item_ids: list[UUID]
    created_task_ids: dict[str, UUID]
    applied_at: str


@router.post("", status_code=202, response_model=ProposalDetail)
def create_proposal(body: NewProposal, request: Request, db: WriteDb, key: Key):
    row = enqueue(db, request.app.state.clock, request.state.request_id, key, body)
    return proposal_view(db, row)


@router.get("", response_model=list[ProposalSummary])
def proposals(db: ReadDb, goal_id: UUID | None = None, generation_status: Generation | None = None,
              limit: Annotated[int, Query(ge=1, le=100)] = 50,
              offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0):
    query = select(Proposal)
    if goal_id:
        query = query.where(Proposal.goal_id == str(goal_id))
    if generation_status:
        query = query.where(Proposal.generation_status == generation_status)
    rows = db.scalars(query.order_by(Proposal.created_at.desc(), Proposal.id).offset(offset).limit(limit))
    return [proposal_view(db, row, detail=False) for row in rows]


@router.get("/{proposal_id}", response_model=ProposalDetail)
def read_proposal(proposal_id: UUID, db: ReadDb):
    return proposal_view(db, get(db, Proposal, str(proposal_id)))


@router.post("/{proposal_id}/retry", status_code=202, response_model=ProposalDetail)
def retry(proposal_id: UUID, body: ExpectedRevision, request: Request, db: WriteDb, key: Key):
    row = enqueue(db, request.app.state.clock, request.state.request_id, key,
                  original=get(db, Proposal, str(proposal_id)), revision=body.expected_revision)
    return proposal_view(db, row)


@router.post("/{proposal_id}/cancel", response_model=ProposalDetail)
def cancel(proposal_id: UUID, body: ExpectedRevision, request: Request, db: WriteDb):
    row = get(db, Proposal, str(proposal_id))
    end_proposal(db, row, body.expected_revision, request.state.request_id, "cancel")
    return proposal_view(db, row)


@router.post("/{proposal_id}/discard", response_model=ProposalDetail)
def discard(proposal_id: UUID, body: ExpectedRevision, request: Request, db: WriteDb):
    row = get(db, Proposal, str(proposal_id))
    end_proposal(db, row, body.expected_revision, request.state.request_id, "discard")
    return proposal_view(db, row)


@router.post("/{proposal_id}/apply", response_model=Applied)
def apply(proposal_id: UUID, body: Application, request: Request, db: WriteDb, key: Key):
    row = get(db, Proposal, str(proposal_id))
    return apply_review(db, request.app.state.clock, request.state.request_id, row, key, body)
