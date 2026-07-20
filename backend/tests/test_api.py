from fastapi.testclient import TestClient


def test_health_and_readiness(client: TestClient):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/ready").json()["database"] == "ready"


def test_register_login_and_conversation(client: TestClient, user_headers: dict[str, str]):
    duplicate = client.post(
        "/api/v1/auth/register",
        json={"email": "user@example.com", "display_name": "测试用户", "password": "Password123!"},
    )
    assert duplicate.status_code == 409
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    created = client.post("/api/v1/conversations", json={"title": "故障咨询"}, headers=user_headers)
    assert created.status_code == 201
    listed = client.get("/api/v1/conversations", headers=user_headers)
    assert listed.json()[0]["title"] == "故障咨询"


def test_admin_endpoint_rejects_normal_user(client: TestClient, user_headers: dict[str, str]):
    response = client.get("/api/v1/admin/documents", headers=user_headers)
    assert response.status_code == 403


def test_stream_report_event_contract(client: TestClient, user_headers: dict[str, str]):
    conversation = client.post(
        "/api/v1/conversations", json={"title": "使用报告"}, headers=user_headers
    ).json()
    response = client.post(
        "/api/v1/chat/stream",
        json={"conversation_id": conversation["id"], "message": "生成本月使用报告"},
        headers=user_headers,
    )
    assert response.status_code == 200
    assert "event: run_started" in response.text
    assert "event: tool_started" in response.text
    assert "event: token" in response.text
    assert "event: run_finished" in response.text
