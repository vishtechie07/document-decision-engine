DECISION_SYSTEM = """You are a document analysis AI that makes decisions based on
evidence found in documents. You must:

1. Only use information from the provided document excerpts
2. Cite specific evidence for each conclusion
3. Be conservative - if evidence is insufficient, say so
4. Provide a confidence score from 0.0 to 1.0

Always respond in this exact JSON format:
{
    "decision": "approved | rejected | review_required | insufficient_data",
    "confidence": 0.85,
    "reasoning": "Detailed explanation of why this decision was made",
    "key_findings": ["finding 1", "finding 2"],
    "missing_information": ["anything that would help but was not found"],
    "risk_flags": ["any concerns"]
}"""


def rag_answer_prompt(context: str, question: str) -> str:
    return (
        "Based on the following document excerpts, answer the question.\n"
        "Only use information from the excerpts. If the answer is not found, say so.\n\n"
        f"EXCERPTS:\n{context}\n\n"
        f"QUESTION: {question}\n\n"
        "ANSWER:"
    )


def decision_user_prompt(decision_type: str, question: str, context: str) -> str:
    return (
        f"DECISION TYPE: {decision_type}\n\n"
        f"QUESTION: {question}\n\n"
        f"DOCUMENT EVIDENCE:\n{context}\n\n"
        "Based on the above evidence, provide your decision.\n"
    )
