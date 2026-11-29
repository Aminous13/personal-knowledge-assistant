"""Private native model channel. The system vault stores each connection independently."""

import json
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, ValidationError

from app.api.schemas import Input
from app.config import DEFAULT_MODEL, MODEL_NAMES
from app.core.errors import Problem
from app.integrations.bailian import GatewayError
from app.integrations.credentials import CredentialsError
from app.integrations.embeddings import BATCH_SIZE, DIMENSIONS
from app.modules.knowledge import AnswerRequest, grounded_answer
from app.modules.model_connections import load_key
from app.modules.knowledge_planning import PlanRequest, propose_plan


EMBEDDING_MODELS = ("qwen3.7-text-embedding", "text-embedding-v4")
DEFAULTS = {"embedding": EMBEDDING_MODELS[0], "answer": DEFAULT_MODEL, "planning": DEFAULT_MODEL}
# Fixed UUIDs also work with Android's UUID-only credential vault.
REFERENCES = {
    "embedding": "d37d70d9-72bb-4367-b08a-643089d30246",
    "answer": "e2b52673-fdce-43b6-9ae8-02dd5ee59da6",
    "planning": "d2e37a1f-b179-41b5-bbe3-0ecfc7ce5173",
}
Channel = Literal["embedding", "answer", "planning"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Command(Input):
    operation: Literal["status", "save", "clear", "embed", "answer", "plan", "test"]
    body: dict


class ChannelRequest(Input):
    channel: Channel


class Connection(Input):
    model: str
    key: Annotated[str, StringConstraints(min_length=1, max_length=512, pattern=r"^[!-~]+\z")]


class SaveConnection(ChannelRequest):
    model: str
    key: Annotated[str, StringConstraints(min_length=1, max_length=512, pattern=r"^[!-~]+\z")] | None = None


class EmbedRequest(Input):
    model: Literal["qwen3.7-text-embedding", "text-embedding-v4"]
    text_type: Literal["document", "query"]
    texts: Annotated[list[Text], Field(min_length=1, max_length=BATCH_SIZE)]


def allowed_models(channel):
    return EMBEDDING_MODELS if channel == "embedding" else MODEL_NAMES


class KnowledgeModels:
    def __init__(self, vault, legacy, chat, embeddings):
        self.vault = vault
        self.legacy = legacy
        self.chat = chat
        self.embeddings = embeddings

    def connection(self, channel):
        raw = self.vault.get(REFERENCES[channel])
        if raw is not None:
            try:
                connection = Connection.model_validate_json(raw)
                if connection.model not in allowed_models(channel):
                    raise ValueError
            except ValueError:
                raise CredentialsError("模型凭据内容无效。") from None
            return connection.model, connection.key, "saved"
        if channel == "planning":
            model, key, _ = self.connection("answer")
            return model, key, "answer" if key else "missing"
        if channel == "answer":
            model, reference = self.legacy()
            key = load_key(self.vault, reference)
            return model, key, "workspace" if key else "missing"
        return DEFAULTS[channel], None, "missing"

    def status(self):
        result = {}
        for channel in REFERENCES:
            model, _, source = self.connection(channel)
            result[channel] = {"model": model, "source": source}
        return result

    def answer(self, body):
        model, key, _ = self.connection("answer")
        if not key:
            raise Problem(409, "AI_CONFIGURATION_ERROR", "请配置问答 API Key。")
        return grounded_answer(body, self.chat, model, key)

    def embed(self, body):
        model, key, _ = self.connection("embedding")
        if not key:
            raise Problem(409, "EMBEDDING_NOT_CONFIGURED", "请配置向量 API Key。")
        if model != body.model:
            raise Problem(409, "EMBEDDING_MODEL_CHANGED", "向量模型已变更。")
        if body.text_type == "query" and len(body.texts) != 1:
            raise Problem(422, "VALIDATION_ERROR", "向量检索每次接收一个问题。")
        vectors = self.embeddings.embed(model=model, key=key, texts=body.texts, text_type=body.text_type)
        return {"model": model, "dimensions": DIMENSIONS, "vectors": vectors}

    def test(self, body):
        model, key, _ = self.connection(body.channel)
        if not key:
            code = "EMBEDDING_NOT_CONFIGURED" if body.channel == "embedding" else "AI_CONFIGURATION_ERROR"
            raise Problem(409, code, "请先配置 API Key。")
        if body.channel == "embedding":
            self.embeddings.embed(model=model, key=key, texts=["Connection test"], text_type="query")
        else:
            self.chat.generate(model=model, api_key=key, system="Return the JSON object required by the schema.",
                               context={"test": "connection"}, schema={"type": "object", "properties": {
                                   "connected": {"type": "boolean", "const": True}},
                                   "required": ["connected"], "additionalProperties": False})
        return {"connected": True}

    def plan(self, body):
        model, key, _ = self.connection("planning")
        if not key:
            raise Problem(409, "AI_CONFIGURATION_ERROR", "请配置规划 API Key，或设置可沿用的问答配置。")
        return propose_plan(body, self.chat, model, key)

    def change(self, operation, data):
        if operation == "clear":
            config = ChannelRequest.model_validate(data)
            self.vault.delete(REFERENCES[config.channel])
        else:
            config = SaveConnection.model_validate(data)
            if config.model not in allowed_models(config.channel):
                raise Problem(422, "VALIDATION_ERROR", "此通道不支持所选模型。")
            key = config.key
            if key is None:
                _, key, _ = self.connection(config.channel)
            if not key:
                code = "EMBEDDING_NOT_CONFIGURED" if config.channel == "embedding" else "AI_CONFIGURATION_ERROR"
                raise Problem(409, code, "请先配置 API Key。")
            record = Connection(model=config.model, key=key).model_dump_json()
            self.vault.put(REFERENCES[config.channel], record)
        # Answer changes also update the effective inherited planning configuration.
        return self.status()

    def request(self, raw):
        try:
            if len(raw) > 65_536:
                raise Problem(422, "VALIDATION_ERROR", "知识请求过长。")
            command = Command.model_validate_json(raw)
            match command.operation:
                case "status":
                    result = self.status()
                case "embed":
                    result = self.embed(EmbedRequest.model_validate(command.body))
                case "plan":
                    result = self.plan(PlanRequest.model_validate(command.body))
                case "test":
                    result = self.test(ChannelRequest.model_validate(command.body))
                case "answer":
                    result = self.answer(AnswerRequest.model_validate(command.body)).model_dump()
                case operation:
                    result = self.change(operation, command.body)
            status = 200
        except ValidationError:
            status, result = 422, {"code": "VALIDATION_ERROR"}
        except Problem as error:
            status, result = error.status, {"code": error.code}
        except GatewayError as error:
            status, result = 503, {"code": error.code}
        except CredentialsError:
            status, result = 503, {"code": "AI_CREDENTIAL_UNAVAILABLE"}
        return json.dumps({"status": status, "body": json.dumps(result, ensure_ascii=False)}, ensure_ascii=False)
