from pathlib import Path

from app.services.documents import build_chunks, chunk_text, parse_document
from docx import Document


def test_chunk_text_preserves_content_and_overlap():
    text = "第一段内容。" * 40 + "\n\n" + "第二段内容。" * 40
    chunks = chunk_text(text, size=120, overlap=20)
    assert len(chunks) >= 2
    assert chunks[0]
    assert "第二段" in chunks[-1]


def test_chunk_text_rejects_blank_content():
    assert chunk_text(" \n\n ") == []


def test_chunk_metadata_contains_heading_and_neighbors(tmp_path: Path):
    path = tmp_path / "manual.md"
    path.write_text("# 维护手册\n\n## 滚刷\n\n" + "清理毛发。" * 180, encoding="utf-8")
    chunks = build_chunks("doc-1", "manual.md", path)
    assert chunks[0]["heading"] == "维护手册 / 滚刷"
    assert chunks[0]["previous_chunk_id"] is None
    assert chunks[0]["next_chunk_id"] == chunks[1]["chunk_id"]
    assert chunks[-1]["next_chunk_id"] is None


def test_docx_parser_preserves_heading_hierarchy(tmp_path: Path):
    path = tmp_path / "manual.docx"
    document = Document()
    document.add_heading("维护手册", level=1)
    document.add_heading("滚刷", level=2)
    document.add_paragraph("请清理缠绕的毛发。")
    document.save(path)
    pages = parse_document(path)
    assert pages == [("# 维护手册\n\n## 滚刷\n\n请清理缠绕的毛发。", None)]
