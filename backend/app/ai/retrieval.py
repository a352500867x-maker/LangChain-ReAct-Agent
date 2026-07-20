import hashlib
import json
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from time import perf_counter
from typing import Any, Literal

from prometheus_client import Histogram
from redis import Redis

from app.ai.providers import get_ai_provider
from app.core.config import get_settings
from app.metrics import retrieval_cache

retrieval_latency = Histogram("robocare_retrieval_seconds", "RAG retrieval latency")


@dataclass
class Citation:
    document_id: str
    filename: str
    page: int | None
    chunk_id: str
    snippet: str
    score: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RetrievalService:
    def __init__(self):
        from qdrant_client import QdrantClient

        self.settings = get_settings()
        self.provider = get_ai_provider()
        self.client = QdrantClient(
            url=self.settings.qdrant_url,
            timeout=self.settings.qdrant_timeout_seconds,
            check_compatibility=False,
        )
        self.redis = Redis.from_url(
            self.settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=0.15,
            socket_timeout=0.15,
        )

    def _cache_key(
        self,
        query: str,
        limit: int,
        strategy: str = "hybrid",
        rerank: bool | None = None,
    ) -> str | None:
        try:
            epoch = self.redis.get("rag:cache:epoch") or "0"
            digest = hashlib.sha256(query.strip().lower().encode("utf-8")).hexdigest()
            rerank_enabled = self.settings.rerank_enabled if rerank is None else rerank
            return f"rag:search:{epoch}:{strategy}:{limit}:{int(rerank_enabled)}:{digest}"
        except Exception:
            retrieval_cache.labels("error").inc()
            return None

    def _invalidate_cache(self) -> None:
        try:
            self.redis.incr("rag:cache:epoch")
        except Exception:
            retrieval_cache.labels("error").inc()

    def ensure_collection(self) -> None:
        from qdrant_client import models
        from qdrant_client.http.exceptions import ApiException

        if self.client.collection_exists(self.settings.qdrant_collection):
            return
        # Multiple Celery workers may reach first-start initialization together.
        # Qdrant returns 409 to all but the winner, so re-check existence before
        # deciding the creation failed.
        try:
            self.client.create_collection(
                collection_name=self.settings.qdrant_collection,
                vectors_config={
                    "dense": models.VectorParams(
                        size=self.settings.vector_size, distance=models.Distance.COSINE
                    )
                },
                sparse_vectors_config={
                    "sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)
                },
            )
        except ApiException:
            if not self.client.collection_exists(self.settings.qdrant_collection):
                raise

    @staticmethod
    @lru_cache
    def _sparse_model():
        from fastembed import SparseTextEmbedding

        return SparseTextEmbedding(model_name="Qdrant/bm25")

    @staticmethod
    def _sparse_text(text: str) -> str:
        """Tokenize Chinese as characters and bigrams for BM25 sparse search."""
        tokens: list[str] = []
        for segment in re.findall(r"[\u4e00-\u9fff]+|[a-zA-Z0-9._-]+", text.lower()):
            if re.fullmatch(r"[\u4e00-\u9fff]+", segment):
                tokens.extend(segment)
                tokens.extend(segment[index : index + 2] for index in range(len(segment) - 1))
            else:
                tokens.append(segment)
        return " ".join(tokens)

    @staticmethod
    def _diversify(points: list[Any], limit: int) -> list[Any]:
        selected: list[Any] = []
        deferred: list[Any] = []
        documents: set[str] = set()
        for point in points:
            document_id = str((point.payload or {}).get("document_id", ""))
            if document_id and document_id not in documents:
                selected.append(point)
                documents.add(document_id)
            else:
                deferred.append(point)
            if len(selected) == limit:
                return selected
        return (selected + deferred)[:limit]

    def index_chunks(self, chunks: list[dict[str, Any]]) -> None:
        from qdrant_client import models

        if not chunks:
            return
        self.ensure_collection()
        texts = [chunk["text"] for chunk in chunks]
        dense_vectors = self.provider.embed_documents(texts)
        sparse_vectors = list(
            self._sparse_model().embed([self._sparse_text(text) for text in texts])
        )
        points = []
        for chunk, dense, sparse in zip(chunks, dense_vectors, sparse_vectors, strict=True):
            points.append(
                models.PointStruct(
                    id=chunk["point_id"],
                    vector={
                        "dense": dense,
                        "sparse": models.SparseVector(
                            indices=sparse.indices.tolist(), values=sparse.values.tolist()
                        ),
                    },
                    payload=chunk,
                )
            )
        self.client.upsert(self.settings.qdrant_collection, points=points, wait=True)
        self._invalidate_cache()

    def delete_document(self, document_id: str) -> None:
        from qdrant_client import models

        if not self.client.collection_exists(self.settings.qdrant_collection):
            return
        self.client.delete(
            self.settings.qdrant_collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id", match=models.MatchValue(value=document_id)
                        )
                    ]
                )
            ),
            wait=True,
        )
        self._invalidate_cache()

    @retrieval_latency.time()
    def search(
        self,
        query: str,
        limit: int = 5,
        *,
        strategy: Literal["dense", "hybrid"] = "hybrid",
        rerank: bool | None = None,
    ) -> list[Citation]:
        from qdrant_client import models

        if not self.client.collection_exists(self.settings.qdrant_collection):
            return []
        cache_key = self._cache_key(query, limit, strategy, rerank)
        if cache_key:
            try:
                cached = self.redis.get(cache_key)
                if cached:
                    retrieval_cache.labels("hit").inc()
                    return [Citation(**item) for item in json.loads(cached)]
                retrieval_cache.labels("miss").inc()
            except Exception:
                retrieval_cache.labels("error").inc()
        started = perf_counter()
        dense = self.provider.embed_query(query)
        candidate_limit = max(limit * 10, 50)
        if strategy == "dense":
            response = self.client.query_points(
                collection_name=self.settings.qdrant_collection,
                query=dense,
                using="dense",
                limit=candidate_limit,
                with_payload=True,
            )
        else:
            sparse_result = next(
                iter(self._sparse_model().query_embed(self._sparse_text(query)))
            )
            response = self.client.query_points(
                collection_name=self.settings.qdrant_collection,
                prefetch=[
                    models.Prefetch(query=dense, using="dense", limit=candidate_limit),
                    models.Prefetch(
                        query=models.SparseVector(
                            indices=sparse_result.indices.tolist(),
                            values=sparse_result.values.tolist(),
                        ),
                        using="sparse",
                        limit=candidate_limit,
                    ),
                ],
                query=models.FusionQuery(fusion=models.Fusion.RRF),
                limit=candidate_limit,
                with_payload=True,
            )
        points = list(response.points)
        rerank_enabled = self.settings.rerank_enabled if rerank is None else rerank
        if rerank_enabled and points:
            order = self.provider.rerank(
                query,
                [str(point.payload.get("text", "")) for point in points],
                min(max(limit * 3, 15), len(points)),
            )
            points = [points[index] for index in order if index < len(points)]
        points = self._diversify(points, limit)
        _ = perf_counter() - started
        citations = [
            Citation(
                document_id=str(point.payload.get("document_id", "")),
                filename=str(point.payload.get("filename", "未知资料")),
                page=point.payload.get("page"),
                chunk_id=str(point.payload.get("chunk_id", point.id)),
                snippet=str(point.payload.get("text", ""))[:280],
                score=round(float(point.score), 4),
            )
            for point in points
        ]
        if cache_key:
            try:
                self.redis.setex(
                    cache_key,
                    self.settings.retrieval_cache_ttl_seconds,
                    json.dumps([item.to_dict() for item in citations], ensure_ascii=False),
                )
            except Exception:
                retrieval_cache.labels("error").inc()
        return citations


@lru_cache
def get_retrieval_service() -> RetrievalService:
    return RetrievalService()
