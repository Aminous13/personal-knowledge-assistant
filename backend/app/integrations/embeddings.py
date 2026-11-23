"""DashScope document and query embeddings with a bounded, validated response."""

from base64 import b64encode
import math
from struct import pack
import time

import httpx

from app.integrations.bailian import _check_status, _parse_json, GatewayError


DIMENSIONS = 1024
BATCH_SIZE = 10
ENDPOINT = "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding/text-embedding"


class EmbeddingGateway:
    def __init__(self, *, transport=None):
        self.transport = transport

    def embed(self, *, model, key, texts, text_type):
        turn = {
            "model": model,
            "input": {"texts": texts},
            "parameters": {"text_type": text_type, "dimension": DIMENSIONS, "output_type": "dense"},
        }
        deadline = time.monotonic() + 30
        try:
            with httpx.Client(timeout=httpx.Timeout(20, connect=5), transport=self.transport,
                              trust_env=False, follow_redirects=False) as client:
                with client.stream("POST", ENDPOINT, json=turn,
                                   headers={"Authorization": f"Bearer {key}"}) as response:
                    _check_status(response.status_code)
                    raw = bytearray()
                    for chunk in response.iter_bytes():
                        if time.monotonic() > deadline:
                            raise GatewayError("AI_TIMEOUT", "百炼向量接口响应超时。")
                        if len(raw) + len(chunk) > 2_000_000:
                            raise GatewayError("AI_OUTPUT_INVALID", "向量响应超过大小上限。")
                        raw.extend(chunk)
        except httpx.TimeoutException:
            raise GatewayError("AI_TIMEOUT", "百炼向量接口响应超时。") from None
        except httpx.HTTPError:
            raise GatewayError("AI_PROVIDER_UNAVAILABLE", "百炼向量接口暂不可用。") from None
        return parse_embeddings(bytes(raw), len(texts))


def parse_embeddings(raw, count):
    try:
        payload = _parse_json(raw)
        entries = payload["output"]["embeddings"]
        if not isinstance(entries, list) or len(entries) != count:
            raise ValueError
        ordered = {}
        for entry in entries:
            index = entry.get("text_index", entry.get("index"))
            vector = entry["embedding"]
            if type(index) is not int or not 0 <= index < count or index in ordered:
                raise ValueError
            if (not isinstance(vector, list) or len(vector) != DIMENSIONS
                    or any(type(value) not in (int, float) for value in vector)):
                raise ValueError
            norm = math.hypot(*vector)
            if not math.isfinite(norm) or norm == 0:
                raise ValueError
            ordered[index] = b64encode(pack(f"<{DIMENSIONS}f", *(value / norm for value in vector))).decode("ascii")
        return [ordered[index] for index in range(count)]
    except (AttributeError, KeyError, OverflowError, TypeError, ValueError, RecursionError):
        raise GatewayError("AI_OUTPUT_INVALID", "百炼返回的向量数据无效。") from None
