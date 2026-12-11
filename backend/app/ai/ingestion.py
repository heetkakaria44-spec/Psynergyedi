"""Repeatable RAG knowledge ingestion pipeline for PostgreSQL + pgvector."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.ai.embeddings import EmbeddingService, get_embedding_service
from app.ai.knowledge import DEFAULT_KNOWLEDGE_DIR, chunk_text, load_knowledge_documents

_PSYNERGY_UUID_NAMESPACE = uuid.UUID("7f3d5d1e-6c9a-4f1b-8c2e-9a0b3c4d5e6f")


def deterministic_document_uuid(external_id: str) -> uuid.UUID:
    """Generate a stable UUID primary key from a knowledge document's external ID."""
    return uuid.uuid5(_PSYNERGY_UUID_NAMESPACE, f"psynergy:knowledge:{external_id}")


def compute_document_hash(doc: dict[str, Any]) -> str:
    """Compute a stable SHA-256 digest of document fields for idempotent updates."""
    canonical = json.dumps(
        {
            "title": doc["title"],
            "source": doc["source"],
            "source_url": doc["source_url"],
            "category": doc["category"],
            "content": doc["content"],
            "metadata": doc.get("metadata", {}),
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class IngestionReport:
    """Structured report returned by the knowledge ingestion pipeline."""

    documents_processed: int = 0
    documents_inserted: int = 0
    documents_updated: int = 0
    documents_unchanged: int = 0
    chunks_generated: int = 0
    embeddings_stored: int = 0
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "documents_processed": self.documents_processed,
            "documents_inserted": self.documents_inserted,
            "documents_updated": self.documents_updated,
            "documents_unchanged": self.documents_unchanged,
            "chunks_generated": self.chunks_generated,
            "embeddings_stored": self.embeddings_stored,
            "errors": self.errors,
        }


def _import_database_models() -> tuple[Any, Any]:
    """Import Heet's canonical SQLAlchemy models when available."""
    try:
        from app.database.models import KnowledgeDocument, KnowledgeEmbedding

        return KnowledgeDocument, KnowledgeEmbedding
    except ImportError as exc:
        raise RuntimeError(
            "Shared database models (app.database.models.KnowledgeDocument, "
            "KnowledgeEmbedding) are not yet available."
        ) from exc


def _open_db_session() -> Any:
    """Open a scoped synchronous SQLAlchemy session via Heet's canonical SessionLocal."""
    try:
        from app.database.session import SessionLocal
    except ImportError as exc:
        raise RuntimeError(
            "Shared database session (app.database.session.SessionLocal) is not yet available."
        ) from exc

    return SessionLocal()


def ingest_knowledge_base(
    *,
    db: Any | None = None,
    knowledge_dir: Path | str | None = None,
    embedding_service: EmbeddingService | None = None,
    chunk_size_words: int = 240,
    overlap_words: int = 40,
    force_reindex: bool = False,
    models: tuple[Any, Any] | None = None,
) -> IngestionReport:
    """Ingest validated knowledge documents and store chunk embeddings in PostgreSQL."""
    report = IngestionReport()
    documents, load_errors = load_knowledge_documents(knowledge_dir or DEFAULT_KNOWLEDGE_DIR)
    report.errors.extend(load_errors)

    if not documents:
        return report

    embedder = embedding_service or get_embedding_service()
    try:
        KnowledgeDocument, KnowledgeEmbedding = models or _import_database_models()
    except RuntimeError as exc:
        report.errors.append(str(exc))
        return report

    owns_session = db is None
    session = db
    if session is None:
        try:
            session = _open_db_session()
        except Exception as exc:  # noqa: BLE001
            report.errors.append(f"Database session error: {exc}")
            return report

    try:
        for doc in documents:
            report.documents_processed += 1
            doc_uuid = deterministic_document_uuid(doc["id"])
            doc_hash = compute_document_hash(doc)
            doc_meta = dict(doc.get("metadata") or {})
            doc_meta["external_id"] = doc["id"]
            doc_meta["content_sha256"] = doc_hash

            try:
                existing = None
                if hasattr(KnowledgeDocument, "external_id"):
                    existing = (
                        session.query(KnowledgeDocument)
                        .filter(KnowledgeDocument.external_id == doc["id"])
                        .first()
                    )
                if existing is None:
                    existing = (
                        session.query(KnowledgeDocument)
                        .filter(KnowledgeDocument.id == doc_uuid)
                        .first()
                    )
                target_doc_id = existing.id if existing is not None else doc_uuid
                existing_hash = None
                if existing is not None and isinstance(existing.document_metadata, dict):
                    existing_hash = existing.document_metadata.get("content_sha256")

                if existing is not None and existing_hash == doc_hash and not force_reindex:
                    existing_chunks = (
                        session.query(KnowledgeEmbedding)
                        .filter(KnowledgeEmbedding.document_id == target_doc_id)
                        .count()
                    )
                    if existing_chunks > 0:
                        report.documents_unchanged += 1
                        continue

                chunks = chunk_text(
                    doc["content"],
                    chunk_size_words=chunk_size_words,
                    overlap_words=overlap_words,
                    metadata={
                        "external_id": doc["id"],
                        "category": doc["category"],
                        "source": doc["source"],
                        "source_url": doc["source_url"],
                        "title": doc["title"],
                    },
                )
                if not chunks:
                    report.errors.append(f"Document '{doc['id']}' produced no usable chunks.")
                    continue

                report.chunks_generated += len(chunks)
                vectors = embedder.embed_batch([c["chunk_text"] for c in chunks])

                now = datetime.now(timezone.utc)
                if existing is None:
                    doc_kwargs: dict[str, Any] = {
                        "id": doc_uuid,
                        "title": doc["title"],
                        "source": doc["source"],
                        "source_url": doc["source_url"],
                        "category": doc["category"],
                        "content": doc["content"],
                        "document_metadata": doc_meta,
                        "created_at": now,
                    }
                    if hasattr(KnowledgeDocument, "external_id"):
                        doc_kwargs["external_id"] = doc["id"]
                    db_doc = KnowledgeDocument(**doc_kwargs)
                    session.add(db_doc)
                    session.flush()
                    report.documents_inserted += 1
                else:
                    if hasattr(existing, "external_id") and not existing.external_id:
                        existing.external_id = doc["id"]
                    existing.title = doc["title"]
                    existing.source = doc["source"]
                    existing.source_url = doc["source_url"]
                    existing.category = doc["category"]
                    existing.content = doc["content"]
                    existing.document_metadata = doc_meta
                    session.query(KnowledgeEmbedding).filter(
                        KnowledgeEmbedding.document_id == target_doc_id
                    ).delete(synchronize_session=False)
                    session.flush()
                    report.documents_updated += 1

                for chunk, vector in zip(chunks, vectors, strict=True):
                    emb_row = KnowledgeEmbedding(
                        id=uuid.uuid4(),
                        document_id=target_doc_id,
                        chunk_text=chunk["chunk_text"],
                        embedding=vector,
                        chunk_index=chunk["chunk_index"],
                        embedding_metadata=chunk["metadata"],
                        created_at=now,
                    )
                    session.add(emb_row)
                    report.embeddings_stored += 1

                session.commit()
            except Exception as exc:  # noqa: BLE001
                session.rollback()
                report.errors.append(f"Failed ingesting '{doc['id']}': {exc}")
    finally:
        if owns_session and session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass

    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest PSYNERGY AI wellness knowledge base.")
    parser.add_argument("--knowledge-dir", type=str, default=None, help="Path to knowledge files.")
    parser.add_argument("--chunk-size", type=int, default=240, help="Chunk size in words.")
    parser.add_argument("--overlap", type=int, default=40, help="Overlap size in words.")
    parser.add_argument("--force", action="store_true", help="Re-embed unchanged documents.")
    args = parser.parse_args(argv)

    report = ingest_knowledge_base(
        knowledge_dir=args.knowledge_dir,
        chunk_size_words=args.chunk_size,
        overlap_words=args.overlap,
        force_reindex=args.force,
    )
    print(json.dumps(report.to_dict(), indent=2))
    return 0 if not report.errors else 1


if __name__ == "__main__":
    sys.exit(main())

