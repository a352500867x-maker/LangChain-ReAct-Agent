from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import IngestionJob, KnowledgeDocument


class KnowledgeRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_documents(self) -> list[KnowledgeDocument]:
        return list(
            self.db.scalars(
                select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())
            )
        )

    def get_document(self, document_id: str) -> KnowledgeDocument | None:
        return self.db.get(KnowledgeDocument, document_id)

    def find_by_hash(self, digest: str) -> KnowledgeDocument | None:
        return self.db.scalar(
            select(KnowledgeDocument).where(KnowledgeDocument.sha256 == digest)
        )

    def next_version(self, filename: str) -> int:
        latest = self.db.scalar(
            select(func.max(KnowledgeDocument.version)).where(
                KnowledgeDocument.filename == filename
            )
        )
        return (latest or 0) + 1

    def add_document_with_job(
        self, document: KnowledgeDocument
    ) -> tuple[KnowledgeDocument, IngestionJob]:
        self.db.add(document)
        self.db.flush()
        job = IngestionJob(document_id=document.id)
        self.db.add(job)
        self.db.commit()
        return document, job

    def get_job(self, job_id: str) -> IngestionJob | None:
        return self.db.get(IngestionJob, job_id)

    def queue_job(self, document: KnowledgeDocument) -> IngestionJob:
        job = IngestionJob(document_id=document.id)
        document.status = "pending"
        self.db.add(job)
        self.db.commit()
        return job

    def reset_job(self, job: IngestionJob) -> None:
        job.status = "queued"
        job.progress = 0
        job.error = None
        self.db.commit()

    def delete(self, document: KnowledgeDocument) -> None:
        self.db.delete(document)
        self.db.commit()
