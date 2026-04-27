import io
from typing import IO

from pypdf import PdfReader
from docx import Document


class UnsupportedFormat(Exception):
    pass


def extract_text(filename: str, raw: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return _from_pdf(io.BytesIO(raw))
    if name.endswith(".docx"):
        return _from_docx(io.BytesIO(raw))
    if name.endswith(".txt") or name.endswith(".md"):
        return raw.decode("utf-8", errors="ignore")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise UnsupportedFormat(f"Unsupported resume format: {filename}")


def _from_pdf(stream: IO[bytes]) -> str:
    reader = PdfReader(stream)
    chunks = []
    for page in reader.pages:
        chunks.append(page.extract_text() or "")
    return "\n".join(chunks).strip()


def _from_docx(stream: IO[bytes]) -> str:
    doc = Document(stream)
    parts = [p.text for p in doc.paragraphs if p.text]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text:
                    parts.append(cell.text)
    return "\n".join(parts).strip()
