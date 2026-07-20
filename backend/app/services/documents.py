import hashlib
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx"}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_document(path: Path) -> list[tuple[str, int | None]]:
    suffix = path.suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError(f"不支持的文件类型：{suffix}")
    if suffix in {".txt", ".md"}:
        return [(path.read_text(encoding="utf-8"), None)]
    if suffix == ".pdf":
        from pypdf import PdfReader

        return [
            ((page.extract_text() or ""), index + 1)
            for index, page in enumerate(PdfReader(path).pages)
        ]
    from docx import Document

    document = Document(str(path))
    lines: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style_name = paragraph.style.name.lower() if paragraph.style else ""
        if style_name.startswith("heading"):
            level_match = re.search(r"\d+", style_name)
            level = min(int(level_match.group()) if level_match else 1, 6)
            lines.append(f"{'#' * level} {text}")
        else:
            lines.append(text)
    return [("\n\n".join(lines), None)]


def chunk_text(text: str, size: int = 700, overlap: int = 100) -> list[str]:
    cleaned = re.sub(r"[ \t]+", " ", text.replace("\x00", ""))
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if not cleaned:
        return []
    paragraphs = [item.strip() for item in cleaned.split("\n\n") if item.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        candidate = f"{current}\n\n{paragraph}".strip()
        if current and len(candidate) > size:
            chunks.append(current)
            current = f"{current[-overlap:]}\n{paragraph}".strip()
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


def build_chunks(document_id: str, filename: str, path: Path) -> list[dict]:
    chunks: list[dict] = []
    counter = 0
    for text, page in parse_document(path):
        for chunk_value in chunk_text(text):
            counter += 1
            chunk_id = f"{document_id}:{counter}"
            chunks.append(
                {
                    "point_id": str(uuid5(NAMESPACE_URL, chunk_id)),
                    "chunk_id": chunk_id,
                    "document_id": document_id,
                    "filename": filename,
                    "page": page,
                    "heading": _heading_path(chunk_value),
                    "text": chunk_value,
                }
            )
    for index, payload in enumerate(chunks):
        payload["previous_chunk_id"] = chunks[index - 1]["chunk_id"] if index else None
        payload["next_chunk_id"] = (
            chunks[index + 1]["chunk_id"] if index + 1 < len(chunks) else None
        )
    return chunks


def _heading_path(text: str) -> str | None:
    hierarchy: dict[int, str] = {}
    for line in text.splitlines():
        match = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if match:
            level = len(match.group(1))
            hierarchy[level] = match.group(2)
            hierarchy = {key: value for key, value in hierarchy.items() if key <= level}
    if hierarchy:
        return " / ".join(hierarchy[key] for key in sorted(hierarchy))
    for line in text.splitlines():
        candidate = line.strip()
        if re.match(r"^第[一二三四五六七八九十百0-9]+[章节篇]", candidate):
            return candidate[:100]
    return None
