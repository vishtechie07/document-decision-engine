import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db, Document, DecisionLog
from app.models.schemas import (
    DecisionRequest,
    DecisionResponse,
    QuestionRequest,
    QuestionResponse,
)
from app.prompts import rag_answer_prompt
from app.rag_utils import citations_from_retrieved
from app.services.decision_engine import make_decision
from app.services.embeddings import generate_embedding
from app.services.vector_store import search_similar_chunks
from app.services.llm_service import ask_llm
from app.config import settings

router = APIRouter(prefix="/api/decisions", tags=["Decisions"])


def _ensure_docs_indexed(document_ids: list[int], db: Session) -> None:
    for doc_id in sorted(set(document_ids)):
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            raise HTTPException(
                status_code=404,
                detail=f"Document {doc_id} not found",
            )
        if doc.status != "indexed":
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Document {doc_id} not indexed yet. "
                    f"POST /api/documents/process/{doc_id} first."
                ),
            )


@router.post("/decide", response_model=DecisionResponse)
async def decide(request: DecisionRequest, db: Session = Depends(get_db)):
    _ensure_docs_indexed(request.document_ids, db)

    try:
        result = await make_decision(
            db=db,
            document_ids=request.document_ids,
            decision_type=request.decision_type,
            question=request.question,
            custom_rules=request.rules,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    log = DecisionLog(
        document_ids=",".join(str(i) for i in request.document_ids),
        decision_type=request.decision_type,
        question=request.question,
        decision=result.decision,
        confidence=result.confidence,
        reasoning=result.reasoning,
        citations=json.dumps([c.model_dump() for c in result.citations]),
    )
    db.add(log)
    db.commit()
    return result


@router.post("/ask", response_model=QuestionResponse)
async def ask_question(request: QuestionRequest, db: Session = Depends(get_db)):
    _ensure_docs_indexed(request.document_ids, db)

    try:
        query_embedding = await generate_embedding(request.question)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    chunks = search_similar_chunks(
        db=db,
        query_embedding=query_embedding,
        document_ids=request.document_ids,
        top_k=settings.top_k_results,
    )

    if not chunks:
        return QuestionResponse(
            answer=(
                "No indexed chunks matched this query in the selected documents. "
                "Try reprocessing the document or broadening the question."
            ),
            citations=[],
        )

    context = "\n\n".join(
        f"[Doc {c['document_id']}, Page {c['page_number']}]: {c['content']}"
        for c in chunks
    )

    prompt = rag_answer_prompt(context, request.question)

    try:
        answer = await ask_llm(prompt)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    return QuestionResponse(
        answer=answer,
        citations=citations_from_retrieved(chunks),
    )


@router.get("/history")
async def decision_history(limit: int = 20, db: Session = Depends(get_db)):
    if limit < 1 or limit > 200:
        raise HTTPException(
            status_code=400,
            detail="limit must be between 1 and 200",
        )
    logs = (
        db.query(DecisionLog)
        .order_by(DecisionLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": log.id,
            "document_ids": log.document_ids,
            "decision_type": log.decision_type,
            "question": log.question,
            "decision": log.decision,
            "confidence": log.confidence,
            "created_at": log.created_at,
        }
        for log in logs
    ]
