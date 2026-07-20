import hashlib
import math
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Any, Protocol

from app.core.config import Settings, get_settings


class AIProvider(Protocol):
    def stream(self, system_prompt: str, user_prompt: str) -> AsyncIterator[str]: ...

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...

    def rerank(self, query: str, documents: list[str], top_n: int) -> list[int]: ...

    def react_model(self) -> Any | None: ...


class FakeProvider:
    """Deterministic offline provider used by tests and the Docker demo mode."""

    def __init__(self, settings: Settings):
        self.vector_size = settings.vector_size

    async def stream(self, system_prompt: str, user_prompt: str) -> AsyncIterator[str]:
        if "月度使用数据" in user_prompt:
            answer = (
                "## 本月设备使用报告\n\n设备运行整体稳定。建议继续保持每周清理滚刷，"
                "并在耗材健康度低于 20% 时及时更换。"
            )
        elif "参考资料" in user_prompt:
            answer = (
                "根据知识库资料，建议先断电检查滚刷、边刷与轮组是否被异物缠绕，再重新启动设备。"
            )
        else:
            answer = "我已收到问题。当前为离线演示模式，请配置模型 API Key 以获得完整智能回答。"
        for index in range(0, len(answer), 12):
            yield answer[index : index + 12]

    def _embed(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        values = [((digest[i % len(digest)] / 255) * 2) - 1 for i in range(self.vector_size)]
        norm = math.sqrt(sum(value * value for value in values)) or 1
        return [value / norm for value in values]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def rerank(self, query: str, documents: list[str], top_n: int) -> list[int]:
        query_terms = set(query.lower())
        ranked = sorted(
            range(len(documents)),
            key=lambda idx: len(query_terms.intersection(set(documents[idx].lower()))),
            reverse=True,
        )
        return ranked[:top_n]

    def react_model(self) -> None:
        return None


class OpenAICompatibleProvider:
    def __init__(self, settings: Settings):
        if not settings.ai_api_key:
            raise RuntimeError("未配置 AI_API_KEY；可设置 AI_PROVIDER=fake 启动离线演示模式")
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings

        self.settings = settings
        self.chat = ChatOpenAI(
            api_key=settings.ai_api_key,
            base_url=settings.ai_base_url,
            model=settings.chat_model,
            temperature=0.2,
            streaming=True,
            timeout=settings.ai_timeout_seconds,
            max_retries=settings.ai_max_retries,
        )
        self.embeddings = OpenAIEmbeddings(
            openai_api_key=settings.ai_api_key,
            openai_api_base=settings.ai_base_url,
            model=settings.embedding_model,
            dimensions=settings.vector_size,
            # DashScope's OpenAI-compatible embeddings endpoint accepts raw
            # strings, not the token-id arrays produced by tiktoken.
            check_embedding_ctx_length=False,
            request_timeout=settings.ai_timeout_seconds,
            max_retries=settings.ai_max_retries,
        )

    async def stream(self, system_prompt: str, user_prompt: str) -> AsyncIterator[str]:
        from langchain_core.messages import HumanMessage, SystemMessage

        async for chunk in self.chat.astream(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        ):
            if isinstance(chunk.content, str) and chunk.content:
                yield chunk.content

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.embeddings.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self.embeddings.embed_query(text)

    def rerank(self, query: str, documents: list[str], top_n: int) -> list[int]:
        if self.settings.ai_provider != "dashscope" or not self.settings.rerank_enabled:
            return list(range(min(top_n, len(documents))))
        try:
            import dashscope

            response = dashscope.TextReRank.call(
                api_key=self.settings.ai_api_key,
                model=self.settings.rerank_model,
                query=query,
                documents=documents,
                top_n=top_n,
                return_documents=False,
                timeout=self.settings.ai_timeout_seconds,
            )
            return [int(item.index) for item in response.output.results]
        except Exception:
            return list(range(min(top_n, len(documents))))

    def react_model(self):
        return self.chat


@lru_cache
def get_ai_provider() -> AIProvider:
    settings = get_settings()
    if settings.ai_provider == "fake":
        return FakeProvider(settings)
    return OpenAICompatibleProvider(settings)
