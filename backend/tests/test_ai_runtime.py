from types import SimpleNamespace

from app.ai.providers import FakeProvider
from app.ai.react_agent import _message_text, run_react_knowledge
from app.ai.retrieval import Citation, RetrievalService
from app.core.config import get_settings
from app.core.privacy import redact_sensitive


def test_sensitive_values_are_redacted():
    text = "邮箱 a@example.com 手机 13812345678 token=secret 身份证 110101199001011234"
    redacted = redact_sensitive(text)
    assert "a@example.com" not in redacted
    assert "13812345678" not in redacted
    assert "secret" not in redacted
    assert "110101199001011234" not in redacted


def test_react_agent_executes_bounded_search(monkeypatch):
    citation = Citation("doc", "手册.md", 3, "doc:1", "清理滚刷", 0.9)

    class Retrieval:
        def search(self, query: str):
            assert query == "滚刷清理"
            return [citation]

    def fake_create_agent(**kwargs):
        assert len(kwargs["middleware"]) == 5

        class Agent:
            def invoke(self, payload):
                assert payload["messages"][0]["content"] == "滚刷异常"
                kwargs["tools"][0].invoke({"search_query": "滚刷清理"})
                return {"messages": [SimpleNamespace(content="参考资料 1：请清理滚刷。")]}

        return Agent()

    monkeypatch.setattr("app.ai.react_agent.create_agent", fake_create_agent)
    result = run_react_knowledge(
        model=object(),
        retrieval=Retrieval(),  # type: ignore[arg-type]
        query="滚刷异常",
        intent="troubleshoot",
    )
    assert result.answer.startswith("参考资料")
    assert result.citations == [citation]


def test_message_blocks_and_fake_provider_model():
    message = SimpleNamespace(
        content=[
            {"type": "text", "text": "第一段"},
            {"type": "output_text", "text": "第二段"},
            {"type": "image", "url": "ignored"},
        ]
    )
    assert _message_text(message) == "第一段第二段"
    assert FakeProvider(get_settings()).react_model() is None


def test_retrieval_cache_key_and_invalidation():
    class RedisStub:
        def __init__(self):
            self.epoch = 2

        def get(self, key: str):
            assert key == "rag:cache:epoch"
            return str(self.epoch)

        def incr(self, key: str):
            assert key == "rag:cache:epoch"
            self.epoch += 1

    service = RetrievalService.__new__(RetrievalService)
    service.settings = get_settings()
    service.redis = RedisStub()
    key = service._cache_key("  滚刷  ", 5)
    assert key and key.startswith("rag:search:2:hybrid:5:")
    service._invalidate_cache()
    assert service.redis.epoch == 3


def test_chinese_sparse_tokens_and_source_diversity():
    tokens = RetrievalService._sparse_text("R10-Pro 滚刷维护")
    assert "r10-pro" in tokens
    assert "滚刷" in tokens
    points = [
        SimpleNamespace(payload={"document_id": "a"}, marker=1),
        SimpleNamespace(payload={"document_id": "a"}, marker=2),
        SimpleNamespace(payload={"document_id": "b"}, marker=3),
        SimpleNamespace(payload={"document_id": "c"}, marker=4),
    ]
    selected = RetrievalService._diversify(points, 3)
    assert [point.marker for point in selected] == [1, 3, 4]
