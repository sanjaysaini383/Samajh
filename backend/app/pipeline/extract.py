"""Turn an uploaded file (PDF / text / markdown) into clean paragraph-separated text."""
from __future__ import annotations

import io
import re
import statistics

_SENTENCE_END = (".", "!", "?", "।", ":", '"', "”", ")")


def extract_text(filename: str, data: bytes) -> str:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext == "pdf":
        raw = _pdf_to_text(data)
    elif ext in {"txt", "md", "text", ""}:
        raw = _decode(data)
    else:
        raise ValueError(f"Unsupported file type .{ext}; upload a PDF, TXT, MD or an image")
    return clean_text(raw)


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _pdf_to_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:  # noqa: BLE001 - a single bad page should not sink the upload
            pages.append("")
    text = "\n\n".join(pages)
    if len(text.strip()) < 50:
        raise ValueError("No text layer found in this PDF; upload a text PDF or a photo of the page instead")
    return text


def clean_text(text: str) -> str:
    """Normalise whitespace and rebuild paragraphs from line-broken text (typical PDF output)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    text = re.sub(r"[ \u00a0]+", " ", text)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # de-hyphenate line breaks
    lines = [ln.strip() for ln in text.split("\n")]
    lines = [ln for ln in lines if not re.fullmatch(r"\d{1,4}", ln or "x")]  # drop bare page numbers

    if "\n\n" in "\n".join(lines):
        # Blank lines already mark paragraphs: join wrapped lines inside each paragraph.
        paragraphs = []
        buffer: list[str] = []
        for ln in lines:
            if ln:
                buffer.append(ln)
            elif buffer:
                paragraphs.append(" ".join(buffer))
                buffer = []
        if buffer:
            paragraphs.append(" ".join(buffer))
        return "\n\n".join(p.strip() for p in paragraphs if p.strip())

    # No blank lines (common for PDF extraction): use line-length heuristics.
    non_empty = [ln for ln in lines if ln]
    if not non_empty:
        return ""
    median = statistics.median(len(ln) for ln in non_empty) if len(non_empty) > 2 else 80
    paragraphs = []
    buffer: list[str] = []
    for ln in non_empty:
        short = len(ln) < 0.6 * median
        looks_heading = short and not ln.endswith(_SENTENCE_END) and len(ln.split()) <= 12
        if looks_heading:
            if buffer:
                paragraphs.append(" ".join(buffer))
                buffer = []
            paragraphs.append(ln)
            continue
        buffer.append(ln)
        if short and ln.endswith(_SENTENCE_END):
            paragraphs.append(" ".join(buffer))
            buffer = []
    if buffer:
        paragraphs.append(" ".join(buffer))
    return "\n\n".join(p.strip() for p in paragraphs if p.strip())


def guess_title(text: str, fallback: str = "Untitled chapter") -> str:
    for line in text.split("\n"):
        line = line.strip()
        if line and len(line) <= 90:
            return line.rstrip(".:")
    return fallback
