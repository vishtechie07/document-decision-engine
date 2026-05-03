from sqlalchemy.orm import Session
from typing import Optional

from app.prompts import DECISION_SYSTEM, decision_user_prompt
from app.rag_utils import citations_from_retrieved
from app.services.embeddings import generate_embedding
from app.services.vector_store import search_similar_chunks
from app.services.llm_service import ask_llm_structured
from app.rules.rule_engine import apply_rules
from app.models.schemas import DecisionResponse


async def make_decision(
    db: Session,
    document_ids: list,
    decision_type: str,
    question: str,
    custom_rules: Optional[dict] = None,
) -> DecisionResponse:
    query_embedding = await generate_embedding(question)

    relevant_chunks = search_similar_chunks(
        db=db,
        query_embedding=query_embedding,
        document_ids=document_ids,
        top_k=8,
    )

    context = build_context(relevant_chunks)
    prompt = decision_user_prompt(decision_type, question, context)

    llm_response = await ask_llm_structured(prompt, DECISION_SYSTEM)

    rules_result = apply_rules(
        decision_type=decision_type,
        llm_output=llm_response,
        chunks=relevant_chunks,
        custom_rules=custom_rules,
    )

    citations = citations_from_retrieved(
        relevant_chunks, excerpt_max=200, ellipsis_if_truncated=True
    )

    final_decision = rules_result.get(
        "override_decision",
        llm_response.get("decision", "review_required"),
    )
    confidence = float(llm_response.get("confidence", 0.5))
    if rules_result.get("confidence_modifier"):
        confidence *= rules_result["confidence_modifier"]

    return DecisionResponse(
        decision=final_decision,
        confidence=round(confidence, 4),
        reasoning=llm_response.get("reasoning", "No reasoning provided"),
        citations=citations,
        rules_applied=rules_result.get("rules_applied", []),
        flags=llm_response.get("risk_flags", []) + rules_result.get("flags", []),
    )


def build_context(chunks: list) -> str:
    parts = []
    for i, chunk in enumerate(chunks):
        parts.append(
            f"[Source {i+1} | Doc {chunk['document_id']} | "
            f"Page {chunk['page_number']} | "
            f"Relevance: {chunk['similarity']:.2f}]\n"
            f"{chunk['content']}"
        )
    return "\n\n---\n\n".join(parts)
