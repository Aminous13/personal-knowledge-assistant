from contextlib import asynccontextmanager
from pathlib import Path
import os
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException

from app.api import goals, knowledge, model_connections, planning, preferences
from app.api.schemas import GapRead
from app.config import default_database
from app.core.clock import now
from app.core.errors import Problem
from app.core.security import LocalSession
from app.db import database_engine, new_id
from app.integrations.backup import exclusive_instance
from app.integrations.bailian import BailianGateway
from app.integrations.credentials import Credentials
from app.maintenance import prepare_database
from app.modules.planning import Worker


class StartupCode(BaseModel):
    model_config = ConfigDict(extra="forbid")
    startup_code: Annotated[str, Field(min_length=1, max_length=256)]


class SessionRead(BaseModel):
    token: str
    expires_in_seconds: int


class ProblemRead(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    instance: str
    code: str
    request_id: str
    errors: list[dict] | None = None
    current_revision: int | None = None
    gaps: list[GapRead] | None = None
    confirmation_token: str | None = None


def problem_response(request, problem):
    base = {
        "type": f"urn:ai-personal-os:problem:{problem.code.lower()}",
        "title": problem.code, "status": problem.status, "detail": problem.detail,
        "instance": request.url.path, "code": problem.code, "request_id": request.state.request_id,
    }
    return JSONResponse(base | problem.extensions, status_code=problem.status, media_type="application/problem+json")


def create_app(database_path: Path | None = None, *, gateway=None, credentials=None, clock=None,
               session_token=None, startup_code=None, start_worker=True, port=8765, dev_origin=None):
    path = (Path(database_path) if database_path is not None else default_database()).resolve()
    local = LocalSession(token=session_token, startup_code=startup_code)
    host = f"127.0.0.1:{port}"
    origins = {f"http://{host}"}
    if dev_origin:
        origins.add(dev_origin)

    @asynccontextmanager
    async def lifespan(app):
        with exclusive_instance(path):
            prepare_database(path)
            engine = database_engine(path)
            app.state.engine = engine
            try:
                worker = Worker(engine, app.state.gateway, app.state.credentials, app.state.clock)
                app.state.worker = worker
                if start_worker:
                    worker.start()
                try:
                    yield
                finally:
                    if start_worker:
                        worker.stop()
            finally:
                engine.dispose()

    app = FastAPI(title="AI Personal OS 后端", version="0.1.0", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.gateway = gateway if gateway is not None else BailianGateway(os.getenv("PERSONAL_OS_BAILIAN_ENDPOINT"))
    app.state.credentials = credentials if credentials is not None else Credentials()
    app.state.clock = clock or now
    app.state.model_lock = Lock()
    app.state.session_token = session_token

    @app.middleware("http")
    async def protect(request, call_next):
        request.state.request_id = new_id()
        supplied_origins = request.headers.getlist("origin")
        writing = request.method not in ("GET", "HEAD", "OPTIONS")
        valid_origin = len(supplied_origins) == 1 and supplied_origins[0] in origins
        if request.headers.getlist("host") != [host] or ((supplied_origins or writing) and not valid_origin):
            response = problem_response(request, Problem(403, "ORIGIN_NOT_ALLOWED", "Host 或 Origin 不受信任。"))
        elif request.method == "POST" and request.url.path == "/api/v1/local-session":
            response = await call_next(request)
        elif len(request.headers.getlist("authorization")) != 1 or not local.authorized(request.headers["authorization"]):
            response = problem_response(request, Problem(401, "LOCAL_SESSION_INVALID", "需要有效的本地会话。"))
            response.headers["WWW-Authenticate"] = "Bearer"
        else:
            response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Problem)
    async def domain_error(request, exc):
        return problem_response(request, exc)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        errors = [{"location": list(error["loc"]), "code": error["type"]} for error in exc.errors()]
        return problem_response(request, Problem(422, "VALIDATION_ERROR", "请求字段校验失败。", errors=errors))

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return problem_response(request, Problem(exc.status_code, f"HTTP_{exc.status_code}", str(exc.detail)))

    @app.post("/api/v1/local-session", response_model=SessionRead, tags=["session"])
    def local_session(body: StartupCode):
        return {"token": local.redeem(body.startup_code), "expires_in_seconds": 8 * 3600}

    @app.get("/health", tags=["health"])
    def health():
        return {"status": "ok"}

    bearer = HTTPBearer(auto_error=False)
    problem_schema = ProblemRead.model_json_schema()
    definitions = problem_schema.pop("$defs")
    # This schema is embedded beneath each response content. OpenAPI's local
    # references are document-relative, so embed the only nested model.
    problem_schema["properties"]["gaps"]["anyOf"][0]["items"] = definitions["GapRead"]
    responses = {
        status: {"description": label, "content": {"application/problem+json": {"schema": problem_schema}}}
        for status, label in (
            (401, "本地会话无效"), (403, "来源不受信任"), (404, "资源不存在"),
            (409, "业务冲突"), (422, "请求校验失败"), (503, "服务暂不可用"),
        )
    }
    api = APIRouter(prefix="/api/v1", dependencies=[Depends(bearer)], responses=responses)
    api.include_router(goals.router)
    api.include_router(preferences.router)
    api.include_router(model_connections.router)
    api.include_router(planning.router)
    api.include_router(knowledge.router)
    app.include_router(api)
    return app
