import os
import re
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Path as PathParam
from sqlalchemy.orm import Session

from app.db.database import get_db, Document, DocumentChunk
from app.models.schemas import DocumentResponse, ProcessResponse
from app.services.document_parser import parse_document, chunk_text
from app.services.embeddings import generate_embeddings_batch
from app.services.vector_store import store_chunks
from app.config import settings

router = APIRouter(prefix="/api/documents", tags=["Documents"])

ALLOWED_EXT = frozenset({".pdf", ".docx", ".doc", ".txt"})
MAX_ORIG_NAME = 180
MAX_TYPE_LEN = 64
_DOC_ID_PATH = PathParam(gt=0, le=2**31 - 1)


def _stored_filename(original: str) -> str:
    base = Path(original or "upload").name
    base = re.sub(r"[^\w.\-]+", "_", base, flags=re.UNICODE).strip("._")
    if not base:
        base = "upload"
    if len(base) > MAX_ORIG_NAME:
        root, ext = os.path.splitext(base)
        base = root[: MAX_ORIG_NAME - len(ext)] + ext
    return f"{uuid.uuid4().hex[:12]}_{base}"


@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = "unknown",
    db: Session = Depends(get_db),
):
    dt = document_type.strip()[:MAX_TYPE_LEN] or "unknown"
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(
            status_code=400,
            detail=(
                f"File type '{ext}' not supported. Allowed: "
                f"{sorted(ALLOWED_EXT)}"
            ),
        )
    stored = _stored_filename(file.filename or "upload")
    os.makedirs(settings.upload_dir, exist_ok=True)
    filepath = os.path.join(settings.upload_dir, stored)
    max_b = settings.max_upload_bytes
    total = 0

    try:
        with open(filepath, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_b:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Upload exceeds maximum size ({max_b} bytes)",
                    )
                out.write(chunk)
    except HTTPException:
        if os.path.isfile(filepath):
            try:
                os.remove(filepath)
            except OSError:
                pass
        raise
    except OSError as e:
        if os.path.isfile(filepath):
            try:
                os.remove(filepath)
            except OSError:
                pass
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")

    doc = Document(filename=stored, document_type=dt, status="uploaded")
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@router.post("/process/{document_id}", response_model=ProcessResponse)
async def process_document(
    document_id: Annotated[int, _DOC_ID_PATH],
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    filepath = os.path.join(settings.upload_dir, doc.filename)
    if not os.path.exists(filepath):
        raise HTTPException(
            status_code=404,
            detail="File not found on disk — re-upload the document.",
        )

    try:
        parsed = parse_document(filepath)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    inner = parsed.get("content")
    inner = inner if isinstance(inner, str) else ""
    if not inner.strip():
        raise HTTPException(
            status_code=400,
            detail=(
                "No extractable text (empty file, scanned PDF without OCR, "
                "or unsupported content).",
            ),
        )

    chunks = chunk_text(parsed["pages"])

    if not chunks:
        raise HTTPException(
            status_code=400,
            detail="Could not chunk document content",
        )

    chunk_texts = [c["content"] for c in chunks]
    try:
        embeddings = await generate_embeddings_batch(chunk_texts)
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(e)) from e

    db.query(DocumentChunk).filter(DocumentChunk.document_id == document_id).delete(
        synchronize_session=False,
    )

    doc.content = inner
    doc.page_count = int(parsed["page_count"] or 0)
    doc.status = "processed"

    try:
        store_chunks(db, document_id, chunks, embeddings)
        doc.status = "indexed"
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to persist chunks: {e}",
        ) from e

    return ProcessResponse(
        document_id=document_id,
        status="indexed",
        chunks_created=len(chunks),
    )


@router.get("/", response_model=list[DocumentResponse])
async def list_documents(db: Session = Depends(get_db)):
    return db.query(Document).order_by(Document.id.desc()).all()


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: Annotated[int, _DOC_ID_PATH],
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.delete("/{document_id}")
async def delete_document(
    document_id: Annotated[int, _DOC_ID_PATH],
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    db.query(DocumentChunk).filter(DocumentChunk.document_id == document_id).delete(
        synchronize_session=False,
    )

    filepath = os.path.join(settings.upload_dir, doc.filename)
    if os.path.exists(filepath):
        try:
            os.remove(filepath)
        except OSError:
            pass

    db.delete(doc)
    db.commit()
    return {"status": "deleted", "document_id": document_id}
