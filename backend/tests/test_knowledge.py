import json

from fastapi.testclient import TestClient
import httpx
import pytest

from app.integrations.bailian import BailianGateway
from app.main import create_app


ORIGIN = "http://127.0.0.1:8765"
TOKEN = "K" * 32
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Origin": ORIGIN}
ENDPOINT = "/api/v1/knowledge/answer"
QUESTION = {
    "question": "用什么校准？",
    "passages": [{"title": "实验笔记", "excerpt": "用参考砝码完成校准。"}],
}


@pytest.mark.parametrize(("blocks", "expected"), [
    ([{"text": "使用参考砝码。", "citations": [1]}], 200),
    ([], 200),
    ([{"text": "引用不存在。", "citations": [2]}], 503),
    ([{"text": "没有引用。", "citations": []}], 503),
])
def test_knowledge_answer_validates_references(tmp_path, monkeypatch, blocks, expected):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "synthetic-knowledge-key")

    def provider(request):
        sent = json.loads(request.content)
        assert json.loads(sent["messages"][1]["content"]) == {
            "question": QUESTION["question"],
            "passages": [{"id": 1, **QUESTION["passages"][0]}],
        }
        return httpx.Response(200, json={"choices": [{
            "finish_reason": "stop",
            "message": {"content": json.dumps({"blocks": blocks}, ensure_ascii=False)},
        }]})

    gateway = BailianGateway(transport=httpx.MockTransport(provider))
    app = create_app(tmp_path / "rag.db", gateway=gateway, session_token=TOKEN, start_worker=False)
    with TestClient(app, base_url=ORIGIN, headers=HEADERS) as client:
        result = client.post(ENDPOINT, json=QUESTION)
    assert result.status_code == expected
    if expected == 200:
        assert result.json() == {"blocks": blocks}
    else:
        assert result.json()["code"] == "AI_OUTPUT_INVALID"


def test_knowledge_answer_does_not_call_provider_without_evidence_or_credentials(tmp_path, monkeypatch):
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)

    def provider(_):
        pytest.fail("No request should reach the provider")

    gateway = BailianGateway(transport=httpx.MockTransport(provider))
    app = create_app(tmp_path / "rag.db", gateway=gateway, session_token=TOKEN, start_worker=False)
    with TestClient(app, base_url=ORIGIN, headers=HEADERS) as client:
        assert client.post(ENDPOINT, json=QUESTION | {"passages": []}).status_code == 422
        response = client.post(ENDPOINT, json=QUESTION)
    assert response.status_code == 409
    assert response.json()["code"] == "AI_CONFIGURATION_ERROR"
