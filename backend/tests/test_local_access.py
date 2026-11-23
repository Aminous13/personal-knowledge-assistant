from fastapi.testclient import TestClient

from app.main import create_app


ORIGIN = "http://127.0.0.1:8765"


def test_session_requires_origin_once_and_secure_reads(tmp_path):
    app = create_app(tmp_path / "test.db", startup_code="private-start", start_worker=False)
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.get("/api/v1/settings").status_code == 401
        route = "/api/v1/local-session"
        data = {"startup_code": "private-start"}
        assert client.post(route, json=data).status_code == 403
        assert client.post(route, headers={"Origin": "null"}, json=data).status_code == 403
        assert client.post(route, headers={"Origin": ORIGIN, "Host": "evil.test"}, json=data).status_code == 403
        granted = client.post(route, headers={"Origin": ORIGIN}, json=data)
        assert granted.status_code == 200
        assert granted.headers["cache-control"] == "no-store"
        auth = {"Authorization": "Bearer " + granted.json()["token"]}
        assert client.post(route, headers={"Origin": ORIGIN}, json=data).status_code == 401
        assert client.get("/api/v1/settings", headers=auth).status_code == 200
        assert client.get("/api/v1/settings", headers=auth | {"Origin": "https://evil.test"}).status_code == 403
        assert client.post("/api/v1/goals", headers=auth, json={"title": "Rejected"}).status_code == 403
        schema = client.get("/openapi.json", headers=auth).json()
        assert "HTTPBearer" in schema["components"]["securitySchemes"]
        problem = schema["paths"]["/api/v1/goals"]["post"]["responses"]["422"]["content"]
        assert "application/problem+json" in problem


def test_model_connection_does_not_accept_or_echo_secret(tmp_path, monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "synthetic-secret-value")
    token = "T" * 32
    app = create_app(tmp_path / "config.db", session_token=token, start_worker=False)
    headers = {"Authorization": f"Bearer {token}", "Origin": ORIGIN}
    with TestClient(app, base_url=ORIGIN, headers=headers) as client:
        endpoint = "/api/v1/model-connection"
        before = client.get(endpoint)
        assert before.json()["configured"] and before.json()["model_name"] == "qwen3.7-plus"
        rejected = client.put(endpoint, json={"model_name": "qwen3.7-flash", "expected_revision": 0,
                                              "api_key": "synthetic-secret-value"})
        assert rejected.status_code == 422
        assert "synthetic-secret-value" not in rejected.text
        changed = client.put(endpoint, json={"model_name": "qwen3.7-flash", "expected_revision": 0})
        assert changed.status_code == 200
        assert changed.json()["configured"]
        assert "credential_reference" not in changed.json()
        assert b"synthetic-secret-value" not in (tmp_path / "config.db").read_bytes()
