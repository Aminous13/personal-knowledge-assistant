"""Local process ASGI transport for the native frontends."""

import asyncio
from concurrent.futures import Future
import json
from secrets import token_urlsafe
import sqlite3
from threading import Thread
from urllib.parse import unquote

import httpx

from app.config import DEFAULT_MODEL, MODEL_NAMES
from app.db import new_id, transaction
from app.integrations.credentials import CredentialsError
from app.main import create_app
from app.modules.audit import record
from app.modules.model_connections import active_connection, save_connection


ORIGIN = "http://127.0.0.1:8765"
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


class EmbeddedBackend:
    def __init__(self, path, credentials, *, gateway=None):
        if sqlite3.sqlite_version_info < (3, 35, 0):
            raise RuntimeError("需要 SQLite 3.35 或更高版本。")
        self.credentials = credentials
        self.token = token_urlsafe(32)
        self.app = create_app(path, credentials=self.credentials,
                              session_token=self.token, gateway=gateway)
        self.ready = Future()
        self.thread = Thread(target=self._run, name="personal-os-backend", daemon=True)
        self.thread.start()
        self.ready.result()
        self.closed = False

    def _run(self):
        try:
            asyncio.run(self._serve())
        except Exception as error:
            if not self.ready.done():
                self.ready.set_exception(error)
            else:
                self.shutdown_error = error

    async def _serve(self):
        self.loop = asyncio.get_running_loop()
        self.finished = asyncio.Event()
        async with self.app.router.lifespan_context(self.app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app), base_url=ORIGIN, trust_env=False,
                headers={"Origin": ORIGIN, "Authorization": f"Bearer {self.token}"},
                follow_redirects=False,
            ) as client:
                self.client = client
                self.ready.set_result(None)
                await self.finished.wait()

    def request(self, method, target, body=None, request_key=None):
        if self.closed:
            raise RuntimeError("后端已关闭。")
        method = method.upper()
        path = unquote(target.split("?", 1)[0])
        if (method not in METHODS or not (path.startswith("/api/v1/") or path in {"/health", "/openapi.json"})
                or path == "/api/v1/local-session" or target.startswith("//") or "\\" in path or "#" in target
                or any(part in {".", ".."} for part in path.split("/"))):
            raise ValueError("只允许调用应用内业务端点。")
        headers = {"Content-Type": "application/json"} if body is not None else {}
        if request_key is not None:
            headers["Idempotency-Key"] = request_key
        call = self.client.request(method, target, content=body, headers=headers)
        result = asyncio.run_coroutine_threadsafe(call, self.loop).result()
        return json.dumps({"status": result.status_code, "contentType": result.headers.get("content-type"),
                           "requestId": result.headers.get("x-request-id"), "body": result.text},
                          ensure_ascii=False)

    def set_credential(self, secret, model=None):
        if self.closed:
            raise RuntimeError("后端已关闭。")
        if not secret or len(secret) > 4096 or not secret.isascii() or any(c.isspace() for c in secret):
            raise ValueError("请输入有效的百炼 API Key。")
        if model is not None and model not in MODEL_NAMES:
            raise ValueError("不支持该模型。")
        engine = self.app.state.engine
        with self.app.state.model_lock:
            with transaction(engine) as db:
                current = active_connection(db)
                previous = current.credential_reference if current else None
                revision = current.revision if current else 0
                model = model or (current.model_name if current else DEFAULT_MODEL)
            identity = new_id()
            self.credentials.put(identity, secret)
            try:
                if self.credentials.get(identity) != secret:
                    raise CredentialsError("系统密钥库读回失败。")
                with transaction(engine, write=True) as db:
                    connection = save_connection(db, revision, model, credential_reference=identity)
                    record(db, new_id(), "model.credential_updated", "model_connection", connection.id)
            except Exception:
                try:
                    self.credentials.delete(identity)
                except CredentialsError:
                    pass
                raise
            if previous is not None:
                self.credentials.delete(previous)

    def close(self):
        if not self.closed:
            self.closed = True
            self.loop.call_soon_threadsafe(self.finished.set)
            self.thread.join()
            if hasattr(self, "shutdown_error"):
                raise RuntimeError("本地后端停止失败。") from self.shutdown_error

