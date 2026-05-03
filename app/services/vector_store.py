from sqlalchemy.orm import Session

from app.db.database import DocumentChunk
from app.config import settings


def store_chunks(
    db: Session, document_id: int, chunks: list, embeddings: list[list[float]]
):
    for chunk, embedding in zip(chunks, embeddings):
        db_chunk = DocumentChunk(
            document_id=document_id,
            chunk_index=chunk["chunk_index"],
            content=chunk["content"],
            page_number=chunk["page_number"],
            embedding=embedding,
        )
        db.add(db_chunk)
    db.flush()


def search_similar_chunks(
    db: Session,
    query_embedding: list[float],
    document_ids: list[int],
    top_k: int | None = None,
) -> list:
    if not document_ids:
        return []
    top_k = top_k or settings.top_k_results
    distance = DocumentChunk.embedding.cosine_distance(query_embedding)

    rows = (
        db.query(DocumentChunk, distance.label("distance"))
        .filter(DocumentChunk.document_id.in_(document_ids))
        .order_by(distance)
        .limit(top_k)
        .all()
    )

    return [
        {
            "id": chunk.id,
            "document_id": chunk.document_id,
            "chunk_index": chunk.chunk_index,
            "content": chunk.content,
            "page_number": chunk.page_number,
            "similarity": 1.0 - float(dist),
        }
        for chunk, dist in rows
    ]
