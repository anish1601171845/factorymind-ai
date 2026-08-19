"""
Ingests the synthetic manual documents in data/manuals/ into Postgres+pgvector.

Run:
    PYTHONPATH=. python3 -m app.rag.ingest
"""
from __future__ import annotations

import os
import uuid
from pathlib import Path

from app.database.session import SessionLocal
from app.models import Document, DocumentChunk
from app.rag.chunking import chunk_text
from app.rag.embeddings import embed_text

# Local dev: this file lives at backend/app/rag/ingest.py, four levels below
# the repo root, so parents[3] finds data/manuals correctly. Inside the
# Docker image, the backend/ directory's contents are copied to /app (so
# this file ends up at /app/app/rag/ingest.py), which changes the parent
# depth relative to the filesystem root -- FACTORYMIND_DATA_DIR lets the
# container set an explicit, unambiguous path instead of relying on that
# relative traversal matching by coincidence. See docker-compose.yml, which
# sets this to /data and mounts ./data there.
_DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "data"
DATA_DIR = Path(os.environ.get("FACTORYMIND_DATA_DIR", str(_DEFAULT_DATA_DIR)))
MANUALS_DIR = DATA_DIR / "manuals"

# (filename, title, document_type, machine_type or None for general)
DOCUMENT_REGISTRY = [
    ("bearing_vibration_guide.txt", "Bearing and Vibration Troubleshooting Guide", "troubleshooting_guide", None),
    ("motor_electrical_guide.txt", "Motor and Electrical Systems Troubleshooting Guide", "troubleshooting_guide", None),
    ("cooling_lubrication_sop.txt", "Cooling and Lubrication Systems Maintenance SOP", "maintenance_sop", None),
    ("pump_and_safety_guide.txt", "Pump and Flow Systems Troubleshooting Guide / Safety Procedures", "troubleshooting_guide", "Industrial Pump"),
    ("sensor_fault_guide.txt", "Sensor Fault Identification Guide", "troubleshooting_guide", None),
]


def ingest_all() -> None:
    db = SessionLocal()
    try:
        # idempotent: clear existing documents before re-ingesting
        db.query(DocumentChunk).delete()
        db.query(Document).delete()
        db.commit()

        total_chunks = 0
        for filename, title, doc_type, machine_type in DOCUMENT_REGISTRY:
            path = MANUALS_DIR / filename
            text = path.read_text(encoding="utf-8")

            doc = Document(
                id=str(uuid.uuid4()),
                title=title,
                document_type=doc_type,
                machine_type=machine_type,
                source=f"data/manuals/{filename}",
            )
            db.add(doc)
            db.flush()

            chunks = chunk_text(text)
            for i, chunk in enumerate(chunks):
                embedding = embed_text(chunk)
                db.add(
                    DocumentChunk(
                        id=str(uuid.uuid4()),
                        document_id=doc.id,
                        content=chunk,
                        embedding=embedding,
                        chunk_metadata={"chunk_index": i, "document_title": title},
                    )
                )
            total_chunks += len(chunks)
            print(f"  ingested '{title}' -> {len(chunks)} chunks")

        db.commit()
        print(f"Done. {len(DOCUMENT_REGISTRY)} documents, {total_chunks} chunks total.")
    finally:
        db.close()


if __name__ == "__main__":
    ingest_all()
