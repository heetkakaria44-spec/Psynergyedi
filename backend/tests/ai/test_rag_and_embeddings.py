"""Unit, ingestion, and real semantic embedding tests for PSYNERGY AI RAG."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.ai.embeddings import EXPECTED_EMBEDDING_DIM, EmbeddingService
from app.ai.ingestion import compute_document_hash, deterministic_document_uuid, ingest_knowledge_base
from app.ai.knowledge import (
    DEFAULT_KNOWLEDGE_DIR,
    chunk_text,
    clean_text,
    load_knowledge_documents,
    validate_knowledge_document,
)
from app.ai.retrieval import (
    compute_cosine_similarity,
    retrieve_knowledge_with_status,
    search_embedded_records,
)


def test_knowledge_base_covers_all_required_categories() -> None:
    docs, errors = load_knowledge_documents(DEFAULT_KNOWLEDGE_DIR)
    assert errors == []
    assert len(docs) >= 13
    categories = {doc["category"] for doc in docs}
    expected = {
        "stress",
        "academic_stress",
        "emotional_regulation",
        "anxiety",
        "grounding",
        "sleep",
        "mindfulness",
        "journaling",
        "healthy_routines",
        "cbt_exercises",
        "social_support",
        "professional_support",
        "crisis_support",
    }
    assert expected.issubset(categories)


def test_invalid_knowledge_document_handling(tmp_path: Path) -> None:
    bad_file = tmp_path / "broken.json"
    bad_file.write_text(json.dumps({"id": "bad-1", "title": "Missing fields"}), encoding="utf-8")

    docs, errors = load_knowledge_documents(tmp_path)
    assert docs == []
    assert len(errors) == 1

    with pytest.raises(ValueError):
        validate_knowledge_document({"id": "x"})


def test_chunk_text_variants_and_metadata_preservation() -> None:
    assert chunk_text("") == []
    assert chunk_text("   \n\n\t  ") == []

    short_chunks = chunk_text("Short wellness note with   irregular   spacing.\n\nSecond line.", metadata={"source": "WHO"})
    assert len(short_chunks) == 1
    assert short_chunks[0]["chunk_index"] == 0
    assert short_chunks[0]["metadata"]["source"] == "WHO"

    # Long document with special characters & overlap check
    words_a = " ".join(f"alpha{i}" for i in range(180))
    words_b = " ".join(f"beta{i}" for i in range(180))
    long_text = f"{words_a}\n\n{words_b}\n\nCafé — 5-4-3-2-1 © test!"
    long_chunks = chunk_text(long_text, chunk_size_words=150, overlap_words=30, metadata={"category": "stress"})
    assert len(long_chunks) >= 3
    assert [c["chunk_index"] for c in long_chunks] == list(range(len(long_chunks)))
    assert all(c["metadata"]["category"] == "stress" for c in long_chunks)

    # Repeated paragraphs still produce valid deduplicated chunks cleanly
    repeated = ("Take slow breaths and pause.\n\n" * 6).strip()
    rep_chunks = chunk_text(repeated, chunk_size_words=200, overlap_words=20)
    assert len(rep_chunks) == 1
    assert clean_text("a\r\n\r\n\r\nb\x00c") == "a\n\nbc"


def test_cosine_similarity_and_search_filtering() -> None:
    v1 = [1.0, 0.0, 0.0]
    v2 = [1.0, 0.0, 0.0]
    v3 = [0.0, 1.0, 0.0]
    assert compute_cosine_similarity(v1, v2) == pytest.approx(1.0)
    assert compute_cosine_similarity(v1, v3) == pytest.approx(0.0)

    records = [
        {
            "document_id": "d1",
            "title": "Sleep Guide",
            "source": "CDC",
            "source_url": "https://www.cdc.gov",
            "category": "sleep",
            "chunk_text": "Keep a consistent wake time.",
            "embedding": [0.95, 0.05, 0.0],
        },
        {
            "document_id": "d2",
            "title": "Stress Guide",
            "source": "WHO",
            "source_url": "https://www.who.int",
            "category": "stress",
            "chunk_text": "Take slow exhales.",
            "embedding": [0.4, 0.9, 0.0],
        },
    ]

    top_all = search_embedded_records(query_vector=[1.0, 0.0, 0.0], records=records, top_k=1, similarity_threshold=0.5)
    assert len(top_all) == 1
    assert top_all[0]["document_id"] == "d1"

    filtered = search_embedded_records(
        query_vector=[1.0, 0.0, 0.0],
        records=records,
        top_k=5,
        category="stress",
        similarity_threshold=0.3,
    )
    assert len(filtered) == 1
    assert filtered[0]["category"] == "stress"

    empty = search_embedded_records(query_vector=[0.0, 0.0, 1.0], records=records, top_k=5, similarity_threshold=0.5)
    assert empty == []


def test_retrieval_reports_unavailable_without_fabricating() -> None:
    class FailingEmbedder:
        def embed_text(self, text: str) -> list[float]:
            raise RuntimeError("model offline")

    res = retrieve_knowledge_with_status("How do I sleep better?", embedding_service=FailingEmbedder())  # type: ignore[arg-type]
    assert res["available"] is False
    assert res["results"] == []
    assert "unavailable" in res["error"].lower()


def test_idempotent_ingestion_with_in_memory_store(tmp_path: Path) -> None:
    doc_payload = {
        "id": "unit-sleep-001",
        "title": "Sleep Test Guide",
        "category": "sleep",
        "source": "CDC",
        "source_url": "https://www.cdc.gov/sleep/about/index.html",
        "content": "Maintain a steady wake schedule and dim screens before bed.",
        "metadata": {"language": "en"},
    }
    (tmp_path / "sleep.json").write_text(json.dumps(doc_payload), encoding="utf-8")

    class FakeCol:
        def __init__(self, name: str) -> None:
            self.name = name

        def __eq__(self, other: Any) -> tuple[str, Any]:
            return (self.name, other)

    class FakeKnowledgeDocument:
        id = FakeCol("id")

        def __init__(self, **kwargs: Any) -> None:
            for k, v in kwargs.items():
                setattr(self, k, v)

    class FakeKnowledgeEmbedding:
        document_id = FakeCol("document_id")

        def __init__(self, **kwargs: Any) -> None:
            for k, v in kwargs.items():
                setattr(self, k, v)

    class FakeQuery:
        def __init__(self, store: list[Any], filters: list[tuple[str, Any]] | None = None) -> None:
            self.store = store
            self.filters = filters or []

        def filter(self, cond: tuple[str, Any]) -> "FakeQuery":
            return FakeQuery(self.store, [*self.filters, cond])

        def _matches(self, item: Any) -> bool:
            return all(getattr(item, k) == v for k, v in self.filters)

        def first(self) -> Any:
            for item in self.store:
                if self._matches(item):
                    return item
            return None

        def count(self) -> int:
            return sum(1 for item in self.store if self._matches(item))

        def delete(self, synchronize_session: bool = False) -> int:
            kept = [item for item in self.store if not self._matches(item)]
            removed = len(self.store) - len(kept)
            self.store[:] = kept
            return removed

    class FakeSession:
        def __init__(self) -> None:
            self.docs: list[FakeKnowledgeDocument] = []
            self.embeddings: list[FakeKnowledgeEmbedding] = []

        def query(self, model: Any) -> FakeQuery:
            return FakeQuery(self.docs if model is FakeKnowledgeDocument else self.embeddings)

        def add(self, obj: Any) -> None:
            if isinstance(obj, FakeKnowledgeDocument):
                self.docs.append(obj)
            else:
                self.embeddings.append(obj)

        def flush(self) -> None:
            pass

        def commit(self) -> None:
            pass

        def rollback(self) -> None:
            pass

    class FakeModel:
        def encode(self, texts: list[str], **kwargs: Any) -> np.ndarray:
            arr = np.zeros((len(texts), EXPECTED_EMBEDDING_DIM), dtype=np.float32)
            arr[:, 0] = 1.0
            return arr

    db = FakeSession()
    embedder = EmbeddingService(model_instance=FakeModel())

    r1 = ingest_knowledge_base(
        db=db,
        knowledge_dir=tmp_path,
        embedding_service=embedder,
        models=(FakeKnowledgeDocument, FakeKnowledgeEmbedding),
    )
    assert r1.documents_processed == 1
    assert r1.documents_inserted == 1
    assert r1.embeddings_stored == 1
    assert r1.errors == []

    # Second run without edits must be idempotent (unchanged, zero duplicates)
    r2 = ingest_knowledge_base(
        db=db,
        knowledge_dir=tmp_path,
        embedding_service=embedder,
        models=(FakeKnowledgeDocument, FakeKnowledgeEmbedding),
    )
    assert r2.documents_processed == 1
    assert r2.documents_unchanged == 1
    assert r2.documents_inserted == 0
    assert len(db.docs) == 1
    assert len(db.embeddings) == 1

    # Updating content updates existing doc cleanly
    doc_payload["content"] = "Updated sleep hygiene advice with consistent wake schedule."
    (tmp_path / "sleep.json").write_text(json.dumps(doc_payload), encoding="utf-8")
    r3 = ingest_knowledge_base(
        db=db,
        knowledge_dir=tmp_path,
        embedding_service=embedder,
        models=(FakeKnowledgeDocument, FakeKnowledgeEmbedding),
    )
    assert r3.documents_updated == 1
    assert len(db.docs) == 1
    assert db.docs[0].id == deterministic_document_uuid("unit-sleep-001")
    assert isinstance(compute_document_hash(validate_knowledge_document(doc_payload)), str)


def test_real_sentence_transformer_embeddings_and_semantic_retrieval() -> None:
    """Real model test using sentence-transformers/all-MiniLM-L6-v2 (384-d)."""
    service = EmbeddingService()
    status = service.is_available(attempt_load=True)
    if not status["available"]:
        pytest.skip(f"Embedding model blocked/unavailable: {status['error']}")

    docs, errors = load_knowledge_documents(DEFAULT_KNOWLEDGE_DIR)
    assert errors == []

    # Embed all real knowledge docs and verify genuine semantic similarity ranking
    doc_vectors = service.embed_batch([f"{d['title']}. {d['content']}" for d in docs])
    assert len(doc_vectors) == len(docs)
    assert all(len(v) == EXPECTED_EMBEDDING_DIM for v in doc_vectors)

    records = [
        {
            "document_id": str(deterministic_document_uuid(d["id"])),
            "title": d["title"],
            "source": d["source"],
            "source_url": d["source_url"],
            "category": d["category"],
            "chunk_text": d["content"],
            "embedding": vec,
        }
        for d, vec in zip(docs, doc_vectors, strict=True)
    ]

    sleep_query_vec = service.embed_text("I cannot fall asleep at night and keep waking up tired")
    sleep_hits = search_embedded_records(query_vector=sleep_query_vec, records=records, top_k=3, similarity_threshold=0.2)
    assert len(sleep_hits) >= 1
    assert sleep_hits[0]["category"] == "sleep"

    exam_query_vec = service.embed_text("I have college exams and overlapping assignment deadlines")
    exam_hits = search_embedded_records(query_vector=exam_query_vec, records=records, top_k=3, similarity_threshold=0.2)
    assert len(exam_hits) >= 1
    assert exam_hits[0]["category"] in {"academic_stress", "stress"}


def test_live_postgresql_rag_ingestion_and_retrieval() -> None:
    """Real PostgreSQL + pgvector ingestion, idempotency, and cosine retrieval test."""
    import os

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.orm import sessionmaker

    from app.ai.retrieval import retrieve_relevant_knowledge
    from app.database.models import KnowledgeDocument, KnowledgeEmbedding

    pg_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not pg_url or not pg_url.startswith("postgresql"):
        pytest.skip("PostgreSQL live RAG test skipped (TEST_DATABASE_URL not set).")

    service = EmbeddingService()
    status = service.is_available(attempt_load=True)
    if not status["available"]:
        pytest.skip(f"Embedding model unavailable: {status['error']}")

    engine = create_engine(pg_url, future=True)
    if not inspect(engine).has_table("knowledge_documents"):
        backend_root = Path(__file__).resolve().parents[2]
        alembic_cfg = Config(str(backend_root / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(backend_root / "alembic"))
        alembic_cfg.set_main_option("sqlalchemy.url", pg_url)
        command.upgrade(alembic_cfg, "head")
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    try:
        with Session() as db:
            db.execute(text("SELECT 1"))
            r1 = ingest_knowledge_base(db=db, embedding_service=service)
            assert r1.errors == []
            assert r1.documents_processed >= 13

            r2 = ingest_knowledge_base(db=db, embedding_service=service)
            assert r2.errors == []
            assert r2.documents_inserted == 0
            assert r2.documents_unchanged >= 13

            doc_count = db.query(KnowledgeDocument).count()
            emb_count = db.query(KnowledgeEmbedding).count()
            assert doc_count >= 13
            assert emb_count >= 13

            hits = retrieve_relevant_knowledge(
                "I cannot sleep and wake up exhausted before exams",
                db=db,
                top_k=3,
                similarity_threshold=0.2,
                embedding_service=service,
            )
            assert len(hits) >= 1
            assert hits[0]["similarity"] >= 0.2
            assert hits[0]["excerpt"]
    finally:
        engine.dispose()

