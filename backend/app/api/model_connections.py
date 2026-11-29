from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, Field

from app.api.dependencies import confirmations
from app.api.schemas import Input
from app.core.errors import Problem, conflict
from app.db import transaction
from app.integrations.bailian import GatewayError
from app.integrations.credentials import CredentialsError
from app.modules.audit import record
from app.modules.model_connections import active_connection, connection_fields, load_key, save_connection
from app.modules.preferences import version


router = APIRouter(tags=["model"])
ModelName = Literal["qwen3.7-plus", "qwen3.7-max", "qwen3.7-flash", "qwen3.8-flash"]


class ConnectionPut(Input):
    provider: Literal["bailian"] = "bailian"
    model_name: ModelName
    expected_revision: Annotated[int, Field(strict=True, ge=0)]


class ConnectionRead(BaseModel):
    id: UUID | None
    provider: Literal["bailian"]
    model_name: ModelName
    revision: int
    configured: bool
    created_at: datetime | None
    updated_at: datetime | None


class ConnectionTest(BaseModel):
    connected: bool
    provider: Literal["bailian"]
    model_name: ModelName


def model_metadata(request):
    with transaction(request.app.state.engine) as db:
        row = active_connection(db)
        return connection_fields(row), row.credential_reference if row else None


@router.get("/model-connection", response_model=ConnectionRead)
def get_model(request: Request):
    fields, reference = model_metadata(request)
    return fields | {"configured": bool(load_key(request.app.state.credentials, reference))}


@router.put("/model-connection", response_model=ConnectionRead)
def put_model(body: ConnectionPut, request: Request):
    with request.app.state.model_lock, transaction(request.app.state.engine, write=True) as db:
        row = save_connection(db, body.expected_revision, body.model_name)
        record(db, request.state.request_id, "model.updated", "model_connection", row.id, model=row.model_name)
        fields, reference = connection_fields(row), row.credential_reference
    return fields | {"configured": bool(load_key(request.app.state.credentials, reference))}


@router.delete("/model-connection/credential", status_code=204)
def delete_credential(request: Request, expected_revision: Annotated[int, Query(ge=0)],
                      confirmation_token: Annotated[str | None, Query(max_length=256)] = None):
    state = request.app.state
    with state.model_lock:
        with transaction(state.engine) as db:
            row = active_connection(db)
            version(row, expected_revision)
            if row is None or row.credential_reference is None:
                return Response(status_code=204)
            identity, reference, model = row.id, row.credential_reference, row.model_name
        payload = ["model.credential_delete", identity, expected_revision]
        tokens = confirmations(request)
        if not tokens.valid(confirmation_token, payload):
            raise conflict("CONFIRMATION_REQUIRED", "请确认删除 Windows 模型凭据。",
                           confirmation_token=tokens.issue(payload))
        try:
            state.credentials.delete(reference)
        except CredentialsError:
            raise Problem(503, "AI_CONFIGURATION_ERROR", "无法删除本机模型凭据。") from None
        with transaction(state.engine, write=True) as db:
            save_connection(db, expected_revision, model, credential_reference=None)
            record(db, request.state.request_id, "model.credential_deleted", "model_connection", identity)
    return Response(status_code=204)


@router.post("/model-connection/test", response_model=ConnectionTest)
def test_model(request: Request):
    fields, reference = model_metadata(request)
    key = load_key(request.app.state.credentials, reference, required=True)
    try:
        request.app.state.gateway.generate(
            model=fields["model_name"], api_key=key,
            system="Return exactly a JSON object with the boolean ok set to true.",
            context={"test": "synthetic connection check"},
            schema={"type": "object", "properties": {"ok": {"type": "boolean", "const": True}},
                    "required": ["ok"], "additionalProperties": False},
        )
    except GatewayError as error:
        raise Problem(503, error.code, error.detail) from None
    return {"connected": True, "provider": "bailian", "model_name": fields["model_name"]}
