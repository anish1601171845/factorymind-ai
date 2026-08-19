"""Simple paragraph-aware chunking for the RAG ingestion pipeline."""
from __future__ import annotations


def chunk_text(text: str, max_chars: int = 600, overlap_chars: int = 80) -> list[str]:
    """
    Splits on blank-line paragraph boundaries first (keeps a maintenance
    procedure's steps together), then hard-wraps any paragraph that's still
    too long. Adjacent chunks overlap slightly so a fact split across a
    boundary is still retrievable from either side.
    """
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    buffer = ""

    for para in paragraphs:
        candidate = f"{buffer}\n\n{para}".strip() if buffer else para
        if len(candidate) <= max_chars:
            buffer = candidate
            continue
        if buffer:
            chunks.append(buffer)
        if len(para) <= max_chars:
            buffer = para
        else:
            # hard-wrap an overlong paragraph
            start = 0
            while start < len(para):
                end = start + max_chars
                chunks.append(para[start:end])
                start = end - overlap_chars
            buffer = ""

    if buffer:
        chunks.append(buffer)
    return chunks
