from app.models.schemas import Citation


def citations_from_retrieved(
    chunks: list[dict],
    excerpt_max: int = 200,
    ellipsis_if_truncated: bool = False,
) -> list[Citation]:
    rows = []
    for c in chunks:
        raw = c.get("content") or ""
        if ellipsis_if_truncated and len(raw) > excerpt_max:
            excerpt = raw[:excerpt_max] + "..."
        else:
            excerpt = raw[:excerpt_max]
        rows.append(
            Citation(
                document_id=c["document_id"],
                chunk_index=c["chunk_index"],
                page_number=c["page_number"],
                excerpt=excerpt,
                relevance_score=round(c["similarity"], 4),
            )
        )
    return rows
