"""The Bailian OpenAI-compatible Chat Completions gateway."""

import json
import math
import re
import time
from typing import Any

import httpx
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry
from referencing.exceptions import Unresolvable


DEFAULT_ENDPOINT = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
_REQUEST_TIMEOUT = httpx.Timeout(connect=8, write=10, read=90, pool=5)
_RESPONSE_SIZE_LIMIT = 4 * 1024 * 1024
_MAX_ATTEMPTS = 3
_INVALID_OUTPUT = "百炼返回了无效或不完整的规划结果。"


class GatewayError(Exception):
    def __init__(self, code: str, detail: str, *, usage: dict | None = None):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.usage = usage if usage is not None else {}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object member")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise ValueError("Non-finite JSON number")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        _reject_constant(value)
    return number


def _parse_json(value: str | bytes) -> Any:
    return json.loads(
        value,
        object_pairs_hook=_unique_object,
        parse_constant=_reject_constant,
        parse_float=_finite_float,
    )


def _token_counts(value: Any, fields: tuple[str, ...]) -> dict:
    if not isinstance(value, dict):
        return {}
    return {
        key: value[key]
        for key in fields
        if type(value.get(key)) is int and 0 <= value[key] <= 2**31 - 1
    }


def _parse_usage(value: Any) -> dict:
    usage = _token_counts(value, ("prompt_tokens", "completion_tokens", "total_tokens"))
    if isinstance(value, dict):
        for field, count in (
            ("prompt_tokens_details", "cached_tokens"),
            ("completion_tokens_details", "reasoning_tokens"),
        ):
            details = _token_counts(value.get(field), (count,))
            if details:
                usage[field] = details
    return usage


def _check_status(status: int) -> None:
    if 200 <= status < 300:
        return
    if status in (401, 403):
        raise GatewayError("AI_AUTHENTICATION_ERROR", "百炼拒绝了当前凭据或模型权限。")
    if status == 429:
        raise GatewayError("AI_RATE_LIMITED", "百炼限制了请求频率或配额。")
    raise GatewayError("AI_PROVIDER_UNAVAILABLE", "百炼未能完成规划请求。")


def _read_result(response_body: bytes, validator: Draft202012Validator) -> tuple[dict, dict]:
    usage = {}
    try:
        envelope = _parse_json(response_body)
        usage = _parse_usage(envelope.get("usage"))
        choice, = envelope["choices"]
        message = choice["message"]
        content = message["content"]
        if choice["finish_reason"] != "stop" or message.get("refusal") or not isinstance(content, str):
            raise ValueError("The response has no complete result")
        payload = _parse_json(content)
        if not isinstance(payload, dict) or not validator.is_valid(payload):
            raise ValueError("The response did not match the schema")
        # Reject escaped lone surrogates before the result reaches UTF-8 storage.
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
    except Unresolvable:
        raise GatewayError("AI_CONFIGURATION_ERROR", "规划输出结构定义包含无效引用。", usage=usage) from None
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError):
        raise GatewayError("AI_OUTPUT_INVALID", _INVALID_OUTPUT, usage=usage) from None
    return payload, usage


class BailianGateway:
    def __init__(self, endpoint: str | None = None, transport: httpx.BaseTransport | None = None):
        try:
            url = httpx.URL(DEFAULT_ENDPOINT if endpoint is None else endpoint)
        except (ValueError, httpx.InvalidURL):
            raise GatewayError("AI_CONFIGURATION_ERROR", "百炼请求地址无效。") from None
        if url.scheme != "https" or not url.host or url.userinfo or url.query or url.fragment:
            raise GatewayError("AI_CONFIGURATION_ERROR", "百炼请求地址必须是 HTTPS 地址且不能包含凭据信息。")
        self._endpoint = url
        self._transport = transport

    def generate(
        self, *, model: str, api_key: str, system: str, context: dict, schema: dict
    ) -> tuple[dict, dict]:
        if not api_key or re.fullmatch(r"[!-~]+", api_key) is None:
            raise GatewayError("AI_CONFIGURATION_ERROR", "百炼 API Key 缺失或格式无效。")
        try:
            Draft202012Validator.check_schema(schema)
            user_content = json.dumps(context, ensure_ascii=False, allow_nan=False)
        except (SchemaError, TypeError, ValueError, RecursionError):
            raise GatewayError("AI_CONFIGURATION_ERROR", "规划请求包含无效的上下文或结构定义。") from None
        validator = Draft202012Validator(
            schema, registry=Registry(), format_checker=Draft202012Validator.FORMAT_CHECKER
        )
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
            "stream": False,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "planning_result", "strict": True, "schema": schema},
            },
        }
        headers = {"Authorization": f"Bearer {api_key}", "Accept-Encoding": "identity"}
        with httpx.Client(
            transport=self._transport,
            timeout=_REQUEST_TIMEOUT,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            for attempt in range(_MAX_ATTEMPTS):
                try:
                    raw = self._post(client, headers, body)
                except httpx.ConnectTimeout:
                    if attempt == _MAX_ATTEMPTS - 1:
                        raise GatewayError("AI_TIMEOUT", "连接百炼超时。") from None
                    time.sleep(0.25 * 2**attempt)
                except httpx.TimeoutException:
                    raise GatewayError("AI_TIMEOUT", "百炼响应超时，处理结果未知。") from None
                except httpx.HTTPError:
                    raise GatewayError("AI_PROVIDER_UNAVAILABLE", "百炼请求未得到可用响应。") from None
                except (TypeError, ValueError):
                    raise GatewayError("AI_CONFIGURATION_ERROR", "规划请求无法编码。") from None
                else:
                    return _read_result(raw, validator)

    def _post(self, client: httpx.Client, headers: dict, body: dict) -> bytes:
        deadline = time.monotonic() + _REQUEST_TIMEOUT.read
        with client.stream("POST", self._endpoint, headers=headers, json=body) as response:
            _check_status(response.status_code)
            payload = bytearray()
            for chunk in response.iter_bytes():
                if time.monotonic() > deadline:
                    raise GatewayError("AI_TIMEOUT", "百炼响应超时，处理结果未知。")
                if len(payload) + len(chunk) > _RESPONSE_SIZE_LIMIT:
                    raise GatewayError("AI_OUTPUT_INVALID", "百炼返回的规划结果超过大小上限。")
                payload.extend(chunk)
            return bytes(payload)
