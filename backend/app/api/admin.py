import hashlib
import json
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.ai.retrieval import get_retrieval_service
from app.api.deps import AdminUser, DbSession
from app.core.config import get_settings
from app.db.models import IngestionJob, KnowledgeDocument
from app.repositories.knowledge import KnowledgeRepository
from app.schemas import DocumentView, JobView
from app.services.documents import ALLOWED_EXTENSIONS
from app.workers.tasks import index_document

router = APIRouter(prefix="/admin", tags=["知识库管理"])


@router.get("/evaluation")
def get_evaluation(_: AdminUser) -> dict:
    result_path = Path("evaluation/latest.json")
    if not result_path.is_file():
        return {"status": "not_run", "dataset_size": 0}
    return {"status": "available", **json.loads(result_path.read_text(encoding="utf-8"))}


@router.get("/documents", response_model=list[DocumentView])
def list_documents(db: DbSession, _: AdminUser) -> list[KnowledgeDocument]:
    return KnowledgeRepository(db).list_documents()


@router.post("/documents", status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    db: DbSession, user: AdminUser, file: Annotated[UploadFile, File()]
) -> dict[str, str]:
    settings = get_settings()
    knowledge = KnowledgeRepository(db)
    filename = Path(file.filename or "").name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="仅支持 PDF、TXT、Markdown 和 DOCX")
    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"文件不能超过 {settings.max_upload_mb} MB")
    digest = hashlib.sha256(content).hexdigest()
    existing = knowledge.find_by_hash(digest)
    if existing:
        raise HTTPException(status_code=409, detail="相同内容的文档已经存在")
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    path = settings.upload_dir / f"{uuid4().hex}{suffix}"
    path.write_bytes(content)
    document = KnowledgeDocument(
        filename=filename,
        source="admin_upload",
        content_type=file.content_type,
        storage_path=str(path.resolve()),
        sha256=digest,
        version=knowledge.next_version(filename),
        uploaded_by=user.id,
    )
    document, job = knowledge.add_document_with_job(document)
    index_document.delay(document.id, job.id)
    return {"document_id": document.id, "job_id": job.id, "status": "queued"}


@router.get("/jobs/{job_id}", response_model=JobView)
def get_job(job_id: str, db: DbSession, _: AdminUser) -> IngestionJob:
    job = KnowledgeRepository(db).get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="索引任务不存在")
    return job


@router.post("/documents/{document_id}/retry", status_code=status.HTTP_202_ACCEPTED)
def retry_document(document_id: str, db: DbSession, _: AdminUser) -> dict[str, str]:
    knowledge = KnowledgeRepository(db)
    document = knowledge.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    if document.status == "processing":
        raise HTTPException(status_code=409, detail="文档正在处理中")
    job = knowledge.queue_job(document)
    index_document.delay(document.id, job.id)
    return {"job_id": job.id, "status": "queued"}


@router.post("/jobs/{job_id}/retry", status_code=status.HTTP_202_ACCEPTED)
def retry_job(job_id: str, db: DbSession, _: AdminUser) -> dict[str, str]:
    knowledge = KnowledgeRepository(db)
    job = knowledge.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="索引任务不存在")
    knowledge.reset_job(job)
    index_document.delay(job.document_id, job.id)
    return {"job_id": job.id, "status": "queued"}


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: str, db: DbSession, _: AdminUser) -> None:
    knowledge = KnowledgeRepository(db)
    document = knowledge.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    get_retrieval_service().delete_document(document.id)
    path = Path(document.storage_path)
    if path.is_file() and path.resolve().is_relative_to(get_settings().upload_dir.resolve()):
        path.unlink()
    knowledge.delete(document)
