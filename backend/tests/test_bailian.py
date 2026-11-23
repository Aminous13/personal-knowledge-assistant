import ctypes
import json
import os
from uuid import uuid4

import httpx
import pytest

from app.integrations.bailian import BailianGateway, GatewayError
from app.integrations import credentials as windows_credentials
from app.integrations.credentials import Credentials, CredentialsError


TEST_KEY = "synthetic-test-key"
SCHEMA = {
    "type": "object",
    "properties": {"summary": {"type": "string"}},
    "required": ["summary"],
    "additionalProperties": False,
}


def generate(handler, **overrides):
    request = {
        "model": "qwen3.7-plus",
        "api_key": TEST_KEY,
        "system": "生成规划",
        "context": {"title": "目标"},
        "schema": SCHEMA,
    }
    request.update(overrides)
    return BailianGateway(transport=httpx.MockTransport(handler)).generate(**request)


def response(content='{"summary":"计划"}', finish_reason="stop", usage=None):
    return httpx.Response(
        200,
        json={
            "choices": [
                {"finish_reason": finish_reason, "message": {"content": content}}
            ],
            "usage": usage,
        },
    )


def test_uses_strict_schema_and_returns_only_allowlisted_usage():
    def handler(request):
        assert request.method == "POST"
        assert request.url.path == "/compatible-mode/v1/chat/completions"
        assert request.headers["Authorization"] == f"Bearer {TEST_KEY}"
        body = json.loads(request.content)
        assert body["model"] == "qwen3.7-plus"
        assert body.get("enable_thinking") is not False
        assert body["stream"] is False
        assert body["messages"][0] == {"role": "system", "content": "生成规划"}
        assert json.loads(body["messages"][1]["content"]) == {"title": "目标"}
        assert body["response_format"]["type"] == "json_schema"
        assert body["response_format"]["json_schema"]["strict"] is True
        assert body["response_format"]["json_schema"]["schema"] == SCHEMA
        return response(
            usage={
                "prompt_tokens": 23,
                "completion_tokens": 5,
                "total_tokens": 28,
                "unknown": "private provider information",
                "prompt_tokens_details": {"cached_tokens": 7, "unexpected": 50},
                "completion_tokens_details": {"reasoning_tokens": True},
            }
        )

    assert generate(handler) == (
        {"summary": "计划"},
        {
            "prompt_tokens": 23,
            "completion_tokens": 5,
            "total_tokens": 28,
            "prompt_tokens_details": {"cached_tokens": 7},
        },
    )


@pytest.mark.parametrize(
    "content",
    (
        "not json",
        '{"summary":"a","summary":"b"}',
        '{"summary": 4}',
        '{"summary":"a","unexpected":"b"}',
        '{"summary":NaN}',
        "[1]",
        None,
    ),
)
def test_rejects_invalid_structured_content(content):
    with pytest.raises(GatewayError) as error:
        generate(lambda _: response(content))
    assert error.value.code == "AI_OUTPUT_INVALID"


def test_rejects_numeric_overflow_even_when_the_schema_allows_numbers():
    with pytest.raises(GatewayError) as error:
        generate(
            lambda _: response('{"value": 1e999999}'),
            schema={"type": "object", "properties": {"value": {"type": "number"}}},
        )
    assert error.value.code == "AI_OUTPUT_INVALID"


def test_rejects_truncated_output_even_when_content_parses():
    with pytest.raises(GatewayError) as error:
        generate(lambda _: response(finish_reason="length", usage={"total_tokens": 28}))
    assert error.value.code == "AI_OUTPUT_INVALID"
    assert error.value.usage == {"total_tokens": 28}


@pytest.mark.parametrize(
    ("status", "code"),
    (
        (307, "AI_PROVIDER_UNAVAILABLE"),
        (401, "AI_AUTHENTICATION_ERROR"),
        (403, "AI_AUTHENTICATION_ERROR"),
        (429, "AI_RATE_LIMITED"),
        (500, "AI_PROVIDER_UNAVAILABLE"),
    ),
)
def test_provider_error_is_safe_and_not_retried(status, code):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1
        return httpx.Response(
            status,
            headers={"Location": "https://elsewhere.invalid/"},
            json={"error": {"message": TEST_KEY}},
        )

    with pytest.raises(GatewayError) as error:
        generate(handler)
    assert error.value.code == code
    assert TEST_KEY not in error.value.detail
    assert attempts == 1


@pytest.mark.parametrize(
    ("timeout", "attempt_limit"),
    ((httpx.ReadTimeout, 1), (httpx.ConnectTimeout, 3)),
)
def test_retries_only_before_request_was_sent(timeout, attempt_limit):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1
        raise timeout(TEST_KEY, request=request)

    with pytest.raises(GatewayError) as error:
        generate(handler)
    assert error.value.code == "AI_TIMEOUT"
    assert TEST_KEY not in error.value.detail
    assert attempts == attempt_limit


def test_rejects_invalid_credential_before_sending_request():
    with pytest.raises(GatewayError) as error:
        generate(lambda _: pytest.fail("An invalid API key was sent"), api_key="bad\r\nkey")
    assert error.value.code == "AI_CONFIGURATION_ERROR"


def test_environment_credential_is_read_only_for_development(monkeypatch):
    credentials = Credentials()
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
    assert credentials.get(None) is None
    monkeypatch.setenv("DASHSCOPE_API_KEY", f" {TEST_KEY} ")
    assert credentials.get(None) == TEST_KEY


@pytest.mark.skipif(os.name != "nt", reason="This test simulates the Windows credential API")
def test_windows_credential_lifecycle_and_no_environment_fallback(monkeypatch):
    class CredentialVault:
        def __init__(self):
            self.entry = None
            self.blob = None

        def CredWriteW(self, value, flags):
            entry = value._obj
            assert entry.TargetName.startswith("AI Personal OS/Bailian/")
            assert entry.Persist == 2
            self.blob = (ctypes.c_ubyte * entry.CredentialBlobSize)()
            ctypes.memmove(self.blob, entry.CredentialBlob, entry.CredentialBlobSize)
            self.entry = windows_credentials._Credential(
                TargetName=entry.TargetName,
                CredentialBlob=self.blob,
                CredentialBlobSize=len(self.blob),
            )
            return True

        def CredReadW(self, target, credential_type, flags, result):
            if self.entry is None or self.entry.TargetName != target:
                ctypes.set_last_error(1168)
                return False
            output = ctypes.cast(result, ctypes.POINTER(ctypes.POINTER(windows_credentials._Credential)))
            output[0] = ctypes.pointer(self.entry)
            return True

        def CredFree(self, result):
            assert result.contents.TargetName == self.entry.TargetName

        def CredDeleteW(self, target, credential_type, flags):
            if self.entry is None or self.entry.TargetName != target:
                ctypes.set_last_error(1168)
                return False
            self.entry = self.blob = None
            return True

    vault = CredentialVault()
    monkeypatch.setattr(windows_credentials, "_credential_manager", lambda: vault)
    monkeypatch.setenv("DASHSCOPE_API_KEY", TEST_KEY)
    credentials = Credentials()
    reference = f"test-{uuid4()}"
    assert credentials.get(reference) is None
    credentials.put(reference, "synthetic-vault-key")
    assert credentials.get(reference) == "synthetic-vault-key"
    credentials.delete(reference)
    credentials.delete(reference)
    assert credentials.get(reference) is None
    with pytest.raises(CredentialsError):
        credentials.put(reference, "bad\r\nkey")
