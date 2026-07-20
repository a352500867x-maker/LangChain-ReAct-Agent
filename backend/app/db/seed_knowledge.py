"""Queue bundled knowledge files for indexing on first Docker startup."""

import shutil
from pathlib import Path

from app.core.config import get_settings
from app.db.models import IngestionJob, KnowledgeDocument, User
from app.db.session import SessionLocal
from app.services.documents import ALLOWED_EXTENSIONS, file_sha256
from app.workers.tasks import index_document
from sqlalchemy import select


def seed_knowledge(source_dir: Path = Path("data")) -> int:
    if not source_dir.is_dir():
        return 0
    settings = get_settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    queued = 0
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.role == "admin").order_by(User.created_at))
        if admin is None:
            raise RuntimeError("请先运行数据库初始化，再导入示例知识库")
        for source in sorted(source_dir.iterdir()):
            if not source.is_file() or source.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue
            digest = file_sha256(source)
            if db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.sha256 == digest)):
                continue
            destination = settings.upload_dir / f"seed-{digest[:16]}{source.suffix.lower()}"
            shutil.copy2(source, destination)
            document = KnowledgeDocument(
                filename=source.name,
                source="bundled_demo",
                content_type={
                    ".pdf": "application/pdf",
                    ".txt": "text/plain",
                    ".md": "text/markdown",
                    ".docx": (
                        "application/vnd.openxmlformats-officedocument."
                        "wordprocessingml.document"
                    ),
                }.get(source.suffix.lower()),
                storage_path=str(destination.resolve()),
                sha256=digest,
                uploaded_by=admin.id,
            )
            db.add(document)
            db.flush()
            job = IngestionJob(document_id=document.id)
            db.add(job)
            db.commit()
            index_document.delay(document.id, job.id)
            queued += 1
    return queued


if __name__ == "__main__":
    print(f"queued={seed_knowledge()}")
