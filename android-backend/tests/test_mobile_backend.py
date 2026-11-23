import json
from pathlib import Path
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend-android" / "src" / "main" / "python"))
from mobile_backend import MobileBackend, install_backup, take_backup


class TestVault:
    __test__ = False

    def __init__(self):
        self.entries = {}

    def get(self, reference):
        return self.entries.get(reference)

    def put(self, reference, secret):
        self.entries[reference] = secret

    def delete(self, reference):
        self.entries.pop(reference, None)


class Gateway:
    def generate(self, **kwargs):
        assert kwargs["api_key"] == "synthetic-key"
        assert kwargs["model"] == "qwen3.7-plus"
        return {"summary": None, "goal_suggestion": None, "items": [{
            "operation": "create", "temporary_ref": "first", "changes": {"title": "Offline application"},
        }]}, {}


def call(backend, method, path, body=None, key=None):
    response = json.loads(backend.request(method, path, json.dumps(body) if body is not None else None, key))
    return response["status"], json.loads(response["body"]) if response["body"] else None


def test_lifecycle_schema_and_private_http_dispatch(tmp_path):
    backend = MobileBackend(tmp_path, TestVault())
    try:
        assert call(backend, "GET", "/health") == (200, {"status": "ok"})
        assert "/api/v1/goals" in call(backend, "GET", "/openapi.json")[1]["paths"]
        status, goal = call(backend, "POST", "/api/v1/goals", {"title": "Android 目标"})
        assert status == 201 and goal["title"] == "Android 目标"
        status, result = call(backend, "PATCH", f"/api/v1/goals/{goal['id']}", {"title": "Missing revision"})
        assert status == 422 and result["code"] == "VALIDATION_ERROR"
        assert call(backend, "GET", "/api/v1/goals?limit=1")[1][0]["id"] == goal["id"]
        for target in ("https://127.0.0.1:8765/api/v1/goals", "//127.0.0.1/api/v1/goals",
                       "/api/v1/%6cocal-session", "/api/v1/../health"):
            with pytest.raises(ValueError):
                backend.request("GET", target)
    finally:
        backend.close()
    with pytest.raises(RuntimeError):
        backend.request("GET", "/health")


def test_credential_and_planning_roundtrip(tmp_path):
    vault = TestVault()
    backend = MobileBackend(tmp_path, vault, gateway=Gateway())
    try:
        assert call(backend, "GET", "/api/v1/model-connection")[1]["configured"] is False
        backend.set_credential("old-synthetic-key", "qwen3.7-max")
        backend.set_credential("synthetic-key", "qwen3.7-plus")
        assert list(vault.entries.values()) == ["synthetic-key"]
        _, model = call(backend, "GET", "/api/v1/model-connection")
        assert model["configured"] and "credential_reference" not in model
        goal = call(backend, "POST", "/api/v1/goals", {"title": "Planning goal"})[1]
        status, proposal = call(backend, "POST", "/api/v1/planning/proposals",
                                {"goal_id": goal["id"], "mode": "decompose"}, "android-generate")
        assert status == 202
        path = "/api/v1/planning/proposals/" + proposal["id"]
        for _ in range(50):
            _, saved = call(backend, "GET", path)
            if saved["generation_status"] == "succeeded":
                break
            time.sleep(0.05)
        assert saved["review_status"] == "draft", saved
        tasks = f"/api/v1/goals/{goal['id']}/tasks"
        assert call(backend, "GET", tasks)[1] == []
        status, _ = call(backend, "POST", path + "/apply", {
            "expected_revision": saved["revision"], "decisions": [{
                "item_id": saved["items"][0]["id"], "decision": "accept",
            }],
        }, "android-apply")
        assert status == 200
        assert call(backend, "GET", tasks)[1][0]["title"] == "Offline application"
    finally:
        backend.close()
    assert b"synthetic-key" not in (tmp_path / "personal-os.db").read_bytes()


def test_backup_requires_stopped_service_checksum_and_confirmation(tmp_path):
    backend = MobileBackend(tmp_path, TestVault())
    try:
        call(backend, "POST", "/api/v1/goals", {"title": "Saved"})
    finally:
        backend.close()
    saved = json.loads(take_backup(tmp_path))
    with pytest.raises(ValueError):
        install_backup(tmp_path, saved["path"], saved["sha256"], False)
    resumed = MobileBackend(tmp_path, TestVault())
    try:
        call(resumed, "POST", "/api/v1/goals", {"title": "After backup"})
    finally:
        resumed.close()
    install_backup(tmp_path, saved["path"], saved["sha256"], True)
    restored = MobileBackend(tmp_path, TestVault())
    try:
        assert [row["title"] for row in call(restored, "GET", "/api/v1/goals")[1]] == ["Saved"]
    finally:
        restored.close()
