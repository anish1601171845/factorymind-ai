"""
search_manual() -- the RAG retrieval tool required by spec section 10/11.

Uses pgvector cosine distance for similarity search, with metadata filtering
so machine-specific documentation is preferred over generic guides when
both exist (spec: "never retrieve documents from unrelated machine types
when machine-specific documentation exists").
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Document, DocumentChunk
from app.rag.embeddings import embed_text


@dataclass
class ManualSearchResult:
    document_title: str
    chunk: str
    similarity: float
    metadata: dict

    def to_dict(self) -> dict:
        return {
            "document_title": self.document_title,
            "chunk": self.chunk,
            "similarity": round(self.similarity, 4),
            "metadata": self.metadata,
        }


def search_manual(db: Session, query: str, machine_type: str | None = None, top_k: int = 4) -> list[ManualSearchResult]:
    """
    If machine_type is given and at least one chunk exists whose parent
    document is scoped to that machine_type, results are restricted to
    {that machine_type} UNION {general documents (machine_type IS NULL)} --
    general troubleshooting guides remain eligible (they cover cross-cutting
    failure modes like bearing wear that apply to any rotating equipment),
    but documents scoped to a DIFFERENT machine_type are excluded.
    """
    query_embedding = embed_text(query)

    stmt = select(DocumentChunk, Document).join(Document, DocumentChunk.document_id == Document.id)

    if machine_type:
        stmt = stmt.where((Document.machine_type == machine_type) | (Document.machine_type.is_(None)))

    # cosine distance operator from pgvector; smaller = more similar
    stmt = stmt.order_by(DocumentChunk.embedding.cosine_distance(query_embedding)).limit(top_k)

    rows = db.execute(stmt).all()
    results = []
    for chunk, doc in rows:
        distance = db.execute(
            select(DocumentChunk.embedding.cosine_distance(query_embedding)).where(DocumentChunk.id == chunk.id)
        ).scalar_one()
        similarity = 1 - float(distance)
        results.append(
            ManualSearchResult(
                document_title=doc.title,
                chunk=chunk.content,
                similarity=similarity,
                metadata={**chunk.chunk_metadata, "document_type": doc.document_type, "machine_type": doc.machine_type},
            )
        )
    return results
