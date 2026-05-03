import os
import re
import subprocess
from shutil import which

import pdfplumber
import pytesseract
from docx import Document as DocxDocument

from app.config import settings


def parse_document(filepath: str) -> dict:
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".pdf":
        return parse_pdf(filepath)
    if ext == ".docx":
        return parse_docx(filepath)
    if ext == ".doc":
        return parse_doc_binary(filepath)
    if ext == ".txt":
        return parse_txt(filepath)
    raise ValueError(f"Unsupported file type: {ext}")


def _ocr_single_pdf_page(filepath: str, zero_based_page: int) -> str:
    from pdf2image import convert_from_path
    from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError

    try:
        images = convert_from_path(
            filepath,
            dpi=settings.pdf_ocr_dpi,
            first_page=zero_based_page + 1,
            last_page=zero_based_page + 1,
        )
    except (PDFInfoNotInstalledError, PDFPageCountError, OSError) as e:
        raise ValueError(f"PDF rasterize failed (poppler installed?): {e}") from e
    if not images:
        return ""
    text = pytesseract.image_to_string(images[0], lang=settings.pdf_ocr_lang) or ""
    return text.strip()


def parse_pdf(filepath: str) -> dict:
    pages: list[dict] = []
    try:
        with pdfplumber.open(filepath) as pdf:
            n = len(pdf.pages)
            if n > settings.pdf_ocr_max_pages:
                raise ValueError(
                    f"PDF exceeds max pages ({settings.pdf_ocr_max_pages}) for ingestion"
                )
            for i, page in enumerate(pdf.pages):
                text = (page.extract_text() or "").strip()
                pages.append({"page_number": i + 1, "text": text})
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"Could not read PDF: {e}") from e

    if settings.pdf_ocr_enabled:
        for i, pg in enumerate(pages):
            if len(pg["text"]) >= settings.pdf_ocr_min_chars:
                continue
            if i >= settings.pdf_ocr_max_pages:
                break
            try:
                oc = _ocr_single_pdf_page(filepath, i)
            except ValueError as e:
                if not any(len(p["text"]) > 0 for p in pages):
                    raise ValueError(f"PDF OCR fallback failed: {e}") from e
                oc = ""
            merged = pg["text"]
            if oc:
                merged = (merged + "\n\n" + oc).strip() if merged else oc
            pages[i]["text"] = merged

    full_text = "\n".join(p["text"] for p in pages if p["text"]).strip()

    if (
        settings.pdf_ocr_enabled
        and not full_text
        and len(pages) <= settings.pdf_ocr_max_pages
    ):
        rebuilt = []
        for i in range(len(pages)):
            try:
                oc = _ocr_single_pdf_page(filepath, i)
            except ValueError as e:
                raise ValueError(
                    f"No digital text found and full-document OCR failed: {e}"
                ) from e
            rebuilt.append({
                "page_number": i + 1,
                "text": (oc or "").strip(),
            })
        pages = rebuilt
        full_text = "\n".join(p["text"] for p in pages if p["text"]).strip()

    return {"content": full_text, "pages": pages, "page_count": len(pages)}


def parse_docx(filepath: str) -> dict:
    try:
        doc = DocxDocument(filepath)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        full_text = "\n".join(paragraphs)
    except Exception as e:
        raise ValueError(f"Could not read DOCX: {e}") from e
    return {
        "content": full_text,
        "pages": [{"page_number": 1, "text": full_text}],
        "page_count": 1,
    }


def parse_doc_binary(filepath: str) -> dict:
    binary = settings.antiword_bin
    if not which(binary):
        raise ValueError(
            f"Legacy .doc requires `{binary}` in PATH "
            "(use the Docker image, or install antiword locally)."
        )
    try:
        proc = subprocess.run(
            [binary, filepath],
            capture_output=True,
            text=True,
            timeout=120,
            errors="replace",
        )
    except subprocess.TimeoutExpired as e:
        raise ValueError(".doc extraction timed out") from e
    except OSError as e:
        raise ValueError(f".doc extraction failed to run: {e}") from e
    raw = proc.stdout.strip()
    if proc.returncode != 0 and not raw:
        msg = (proc.stderr or "").strip() or f"exit {proc.returncode}"
        raise ValueError(f"Could not read DOC: antiword reported: {msg[:500]}")
    full_text = re.sub(r"[ \t]+\r?\n", "\n", raw)
    full_text = re.sub(r"\n{4,}", "\n\n\n", full_text).strip()
    return {
        "content": full_text,
        "pages": [{"page_number": 1, "text": full_text}],
        "page_count": 1,
    }


def parse_txt(filepath: str) -> dict:
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
    except UnicodeDecodeError as e:
        raise ValueError(
            "Text file must be UTF-8 encoded (or convert it before upload)."
        ) from e
    except OSError as e:
        raise ValueError(f"Could not read file: {e}") from e
    return {
        "content": content,
        "pages": [{"page_number": 1, "text": content}],
        "page_count": 1,
    }


def chunk_text(
    pages: list,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list:
    chunk_size = chunk_size or settings.chunk_size
    chunk_overlap = chunk_overlap or settings.chunk_overlap
    if chunk_overlap >= chunk_size:
        raise ValueError(
            "Configuration error: chunk_overlap must be less than chunk_size"
        )
    stride = chunk_size - chunk_overlap
    if stride < 1:
        stride = 1

    chunks = []
    chunk_index = 0
    for page in pages:
        text = page.get("text") or ""
        page_num = page.get("page_number", 1)
        words = text.split()
        for i in range(0, len(words), stride):
            chunk_words = words[i : i + chunk_size]
            if not chunk_words:
                continue
            chunks.append({
                "chunk_index": chunk_index,
                "content": " ".join(chunk_words),
                "page_number": page_num,
            })
            chunk_index += 1
    return chunks
