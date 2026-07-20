from pathlib import Path

from app.ai.retrieval import get_retrieval_service
from app.db.models import IngestionJob, KnowledgeDocument
from app.db.session import SessionLocal
from app.services.documents import build_chunks
from app.workers.celery_app import celery_app


@celery_app.task(
    name="app.workers.tasks.index_document",
    autoretry_for=(ConnectionError,),
    retry_backoff=True,
    max_retries=3,
)
def index_document(document_id: str, job_id: str) -> dict[str, int]:
    with SessionLocal() as db:
        document = db.get(KnowledgeDocument, document_id)
        job = db.get(IngestionJob, job_id)
        if document is None or job is None:
            raise ValueError("索引任务关联的文档不存在")
        try:
            job.status = "processing"
            job.progress = 10
            document.status = "processing"
            db.commit()
            chunks = build_chunks(document.id, document.filename, Path(document.storage_path))
            job.progress = 45
            db.commit()
            retrieval = get_retrieval_service()
            retrieval.delete_document(document.id)
            retrieval.index_chunks(chunks)
            document.status = "ready"
            document.chunk_count = len(chunks)
            job.status = "completed"
            job.progress = 100
            db.commit()
            return {"chunks": len(chunks)}
        except Exception as exc:
            document.status = "failed"
            job.status = "failed"
            job.error = str(exc)[:2000]
            db.commit()
            raise
