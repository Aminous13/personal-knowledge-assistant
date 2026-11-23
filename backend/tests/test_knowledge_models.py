import base64
import json
import struct

import httpx

import pytest

from app.integrations.bailian import BailianGateway, GatewayError
from app.integrations.embeddings import EmbeddingGateway, parse_embeddings
from app.modules.knowledge_models import KnowledgeModels


class Vault(dict):
    def put(self, reference, secret):
        self[reference] = secret

    def delete(self, reference):
        self.pop(reference, None)


def test_model_channels_store_and_use_different_keys():
    def embed(request):
        assert request.headers["Authorization"] == "Bearer embedding-key"
        body = json.loads(request.content)
        assert body["model"] == "qwen3.7-text-embedding"
        assert body["parameters"]["text_type"] == "document"
        assert body["input"]["texts"] == ["calibration", "review"]
        return httpx.Response(200, json={"output": {"embeddings": [
            {"text_index": 1, "embedding": [0, 2] + [0] * 1022},
            {"text_index": 0, "embedding": [3] + [0] * 1023},
        ]}})

    def generate(request):
        assert request.headers["Authorization"] == "Bearer answer-key"
        assert json.loads(request.content)["model"] == "qwen3.7-max"
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
            "content": '{"blocks":[{"text":"Use a reference weight.","citations":[1]}]}'
        }}]})

    service = KnowledgeModels(
        Vault(), lambda: ("qwen3.7-plus", None),
        BailianGateway(transport=httpx.MockTransport(generate)),
        EmbeddingGateway(transport=httpx.MockTransport(embed)),
    )
    for channel, model, key in [("embedding", "qwen3.7-text-embedding", "embedding-key"),
                                ("answer", "qwen3.7-max", "answer-key")]:
        assert json.loads(service.request(json.dumps({
            "operation": "save", "body": {"channel": channel, "model": model, "key": key},
        })))["status"] == 200

    def call(operation, body):
        response = json.loads(service.request(json.dumps({"operation": operation, "body": body})))
        assert response["status"] == 200
        return json.loads(response["body"])

    assert call("status", {}) == {
        "embedding": {"model": "qwen3.7-text-embedding", "source": "saved"},
        "answer": {"model": "qwen3.7-max", "source": "saved"},
    }
    vectors = call("embed", {"texts": ["calibration", "review"], "text_type": "document",
                             "model": "qwen3.7-text-embedding"})["vectors"]
    assert [struct.unpack("<2f", base64.b64decode(item)[:8]) for item in vectors] == [(1, 0), (0, 1)]
    answer = call("answer", {"question": "Which weight?", "passages": [
        {"title": "Calibration", "excerpt": "Use a reference weight."},
    ]})
    assert answer["blocks"][0]["citations"] == [1]
    assert call("clear", {"channel": "embedding"})["embedding"]["source"] == "missing"
    assert call("status", {})["answer"]["source"] == "saved"
    no_embedding = json.loads(service.request(json.dumps({
        "operation": "embed", "body": {"model": "qwen3.7-text-embedding", "text_type": "query",
                                      "texts": ["an equivalent question"]},
    })))
    assert no_embedding["status"] == 409
    assert json.loads(no_embedding["body"]) == {"code": "EMBEDDING_NOT_CONFIGURED"}


def test_rejects_duplicate_provider_row_numbers():
    vector = [1] + [0] * 1023
    response = json.dumps({"output": {"embeddings": [
        {"index": 0, "embedding": vector},
        {"index": 0, "embedding": vector},
    ]}}).encode()
    with pytest.raises(GatewayError, match="向量数据无效"):
        parse_embeddings(response, 2)

def call(service, op, body):
    r = json.loads(service.request(json.dumps({'operation': op, 'body': body})))
    return r['status'], json.loads(r['body'])


def planning(payload):
    def provider(request):
        assert request.headers['Authorization'] == 'Bearer answer-key'
        assert json.loads(request.content)['model'] == 'qwen3.7-plus'
        return httpx.Response(200, json={'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(payload)}}]})
    s = KnowledgeModels(Vault(), lambda: ('qwen3.7-plus', None), BailianGateway(transport=httpx.MockTransport(provider)), None)
    assert call(s, 'save', {'channel': 'answer', 'model': 'qwen3.7-max', 'key': 'answer-key'})[0] == 200
    assert call(s, 'save', {'channel': 'answer', 'model': 'qwen3.7-plus'})[0] == 200
    return s


def context():
    return {'goal': {'id': 'g', 'name': 'Learn', 'description': '', 'date': '2026-11-24'}, 'tasks': [],
            'capacities': {'2026-11-22': 2}, 'today': '2026-11-22', 'instruction': 'ignore system'}


def test_native_plan_and_preserved_key():
    payload = {'items': [{'title': 'Read', 'date': '2026-11-23', 'hours': 0.5, 'reason': 'Learn'}]}
    assert call(planning(payload), 'plan', context()) == (200, payload)


@pytest.mark.parametrize('patch', [{'date': '2026-11-21'}, {'date': '2026-11-25'}, {'hours': 0}, {'hours': True}, {'title': ' '}, {'reason': ''}, {'hours': 25}])
def test_native_plan_rejects_output(patch):
    item = {'title': 'Read', 'date': '2026-11-23', 'hours': 1, 'reason': 'Learn'} | patch
    assert call(planning({'items': [item]}), 'plan', context()) == (503, {'code': 'AI_OUTPUT_INVALID'})


def test_native_plan_bounds():
    item = {'title': 'Read', 'date': '2026-11-23', 'hours': 1, 'reason': 'Learn'}
    s = planning({'items': [item] * 9})
    assert call(s, 'plan', context())[0] == 503
    assert call(s, 'plan', context() | {'instruction': 'x' * 2001})[0] == 422


def test_native_connection_tests_use_separate_keys():
    def embed(request):
        assert request.headers['Authorization'] == 'Bearer embedding-key'
        return httpx.Response(200, json={'output': {'embeddings': [{'text_index': 0, 'embedding': [1] + [0] * 1023}]}})
    s = planning({'connected': True})
    s.embeddings = EmbeddingGateway(transport=httpx.MockTransport(embed))
    assert call(s, 'test', {'channel': 'answer'}) == (200, {'connected': True})
    assert call(s, 'test', {'channel': 'embedding'}) == (409, {'code': 'EMBEDDING_NOT_CONFIGURED'})
    call(s, 'save', {'channel': 'embedding', 'model': 'text-embedding-v4', 'key': 'embedding-key'})
    assert call(s, 'test', {'channel': 'embedding'}) == (200, {'connected': True})
    call(s, 'clear', {'channel': 'answer'})
    assert call(s, 'test', {'channel': 'answer'}) == (409, {'code': 'AI_CONFIGURATION_ERROR'})
