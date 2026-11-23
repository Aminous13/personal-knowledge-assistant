from fastapi import APIRouter, Request

from app.api.model_connections import model_metadata
from app.modules.knowledge import Answer, AnswerRequest, grounded_answer
from app.modules.model_connections import load_key


router = APIRouter(tags=["knowledge"])


@router.post("/knowledge/answer", response_model=Answer)
def answer(body: AnswerRequest, request: Request):
    state = request.app.state
    fields, reference = model_metadata(request)
    key = load_key(state.credentials, reference, required=True)
    return grounded_answer(body, state.gateway, fields["model_name"], key)
