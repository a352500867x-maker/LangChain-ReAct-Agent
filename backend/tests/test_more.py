import json
from pathlib import Path

import pytest
from app.ai.providers import FakeProvider
from app.ai.retrieval import Citation
from app.core.config import get_settings
from app.services.documents import build_chunks, file_sha256, parse_document
from fastapi.testclient import TestClient


@pytest.mark.asyncio
async def test_fake_provider_stream_embeddings_and_rerank():
    provider = FakeProvider(get_settings())
    chunks = [part async for part in provider.stream("system", "参考资料：滚刷被异物缠绕")]
    assert "知识库" in "".join(chunks)
    report = [part async for part in provider.stream("system", "月度使用数据：24 次")]
    assert "使用报告" in "".join(report)
    offline = [part async for part in provider.stream("system", "你好")]
    assert "离线演示" in "".join(offline)
    vectors = provider.embed_documents(["滚刷", "滤网"])
    assert len(vectors) == 2
    assert len(provider.embed_query("滚刷")) == get_settings().vector_size
    assert provider.rerank("滚刷", ["滤网", "滚刷清理"], 1) == [1]


def test_document_parsing_hash_and_chunks(tmp_path: Path):
    path = tmp_path / "guide.txt"
    path.write_text("滚刷维护方法。\n\n" * 80, encoding="utf-8")
    assert len(file_sha256(path)) == 64
    assert parse_document(path)[0][1] is None
    chunks = build_chunks("doc-1", "guide.txt", path)
    assert len(chunks) >= 2
    assert chunks[0]["document_id"] == "doc-1"
    unsupported = tmp_path / "guide.exe"
    unsupported.write_text("no", encoding="utf-8")
    with pytest.raises(ValueError):
        parse_document(unsupported)


def test_auth_refresh_me_and_invalid_login(client: TestClient, user_headers: dict[str, str]):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "Password123!"},
    ).json()
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert refreshed.status_code == 200
    assert client.get("/api/v1/auth/me", headers=user_headers).json()["email"] == "user@example.com"
    invalid = client.post(
        "/api/v1/auth/login", json={"email": "user@example.com", "password": "wrong"}
    )
    assert invalid.status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401


def test_conversation_messages_feedback_and_delete(
    client: TestClient, user_headers: dict[str, str]
):
    conversation = client.post(
        "/api/v1/conversations", json={"title": "报告"}, headers=user_headers
    ).json()
    stream = client.post(
        "/api/v1/chat/stream",
        json={"conversation_id": conversation["id"], "message": "生成本月使用报告"},
        headers=user_headers,
    )
    run_started = next(
        json.loads(line[5:])
        for line in stream.text.splitlines()
        if line.startswith("data:") and "run_id" in line
    )
    messages = client.get(
        f"/api/v1/conversations/{conversation['id']}/messages", headers=user_headers
    )
    assert len(messages.json()) == 2
    feedback = client.post(
        "/api/v1/feedback",
        json={"run_id": run_started["run_id"], "rating": 1, "comment": "有帮助"},
        headers=user_headers,
    )
    assert feedback.status_code == 201
    deleted = client.delete(f"/api/v1/conversations/{conversation['id']}", headers=user_headers)
    assert deleted.status_code == 204
    assert (
        client.get(
            f"/api/v1/conversations/{conversation['id']}/messages", headers=user_headers
        ).status_code
        == 404
    )


def test_knowledge_stream_returns_citations(
    client: TestClient, user_headers: dict[str, str], monkeypatch
):
    class FakeRetrieval:
        def search(self, _: str):
            return [
                Citation(
                    document_id="doc-1",
                    filename="故障排除.txt",
                    page=2,
                    chunk_id="doc-1:1",
                    snippet="检查滚刷是否缠绕异物。",
                    score=0.92,
                )
            ]

    monkeypatch.setattr("app.ai.workflow.get_retrieval_service", lambda: FakeRetrieval())
    conversation = client.post(
        "/api/v1/conversations", json={"title": "排障"}, headers=user_headers
    ).json()
    response = client.post(
        "/api/v1/chat/stream",
        json={"conversation_id": conversation["id"], "message": "滚刷异常怎么办"},
        headers=user_headers,
    )
    assert "event: citations" in response.text
    assert "故障排除.txt" in response.text


def test_admin_document_lifecycle(client: TestClient, monkeypatch, tmp_path: Path):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@robocare.ai", "password": "Admin123!"},
    ).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    settings = get_settings()
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    queued: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "app.api.admin.index_document.delay",
        lambda document_id, job_id: queued.append((document_id, job_id)),
    )
    upload = client.post(
        "/api/v1/admin/documents",
        headers=headers,
        files={"file": ("manual.txt", "滚刷保养说明", "text/plain")},
    )
    assert upload.status_code == 202
    assert queued
    job_id = upload.json()["job_id"]
    assert client.get(f"/api/v1/admin/jobs/{job_id}", headers=headers).status_code == 200
    assert len(client.get("/api/v1/admin/documents", headers=headers).json()) == 1

    class FakeRetrieval:
        def delete_document(self, _: str):
            return None

    monkeypatch.setattr("app.api.admin.get_retrieval_service", lambda: FakeRetrieval())
    document_id = upload.json()["document_id"]
    assert (
        client.delete(f"/api/v1/admin/documents/{document_id}", headers=headers).status_code == 204
    )
