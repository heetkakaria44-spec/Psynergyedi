"""Semantic similarity retrieval over pgvector-stored wellness knowledge."""

from __future__ import annotations

import os
from typing import Any

import numpy as np

from app.ai.embeddings import EmbeddingService, get_embedding_service

DEFAULT_TOP_K = 5
DEFAULT_SIMILARITY_THRESHOLD = 0.25


def get_default_top_k() -> int:
    raw = os.getenv("RAG_TOP_K", "").strip()
    if raw:
        try:
            val = int(raw)
            if val > 0:
                return val
        except ValueError:
            pass
    return DEFAULT_TOP_K


def get_default_similarity_threshold() -> float:
    raw = os.getenv("RAG_SIMILARITY_THRESHOLD", "").strip()
    if raw:
        try:
            val = float(raw)
            if 0.0 <= val <= 1.0:
                return val
        except ValueError:
            pass
    return DEFAULT_SIMILARITY_THRESHOLD


def compute_cosine_similarity(vec_a: list[float] | np.ndarray, vec_b: list[float] | np.ndarray) -> float:
    """Compute exact cosine similarity in [-1.0, 1.0] between two vectors."""
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    if a.shape != b.shape or a.size == 0:
        raise ValueError("Vectors must have matching non-empty shapes for cosine similarity.")
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def search_embedded_records(
    *,
    query_vector: list[float],
    records: list[dict[str, Any]],
    top_k: int = DEFAULT_TOP_K,
    category: str | None = None,
    similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
) -> list[dict[str, Any]]:
    """Rank pre-embedded chunk records by cosine similarity (pure vector math helper)."""
    if not records or top_k <= 0:
        return []

    target_category = category.strip().lower() if isinstance(category, str) and category.strip() else None
    scored: list[dict[str, Any]] = []

    for rec in records:
        if not isinstance(rec, dict):
            continue
        rec_cat = str(rec.get("category", "")).strip().lower()
        if target_category and rec_cat != target_category:
            continue
        emb = rec.get("embedding")
        if not emb:
            continue
        sim = compute_cosine_similarity(query_vector, emb)
        if sim < similarity_threshold:
            continue
        scored.append(
            {
                "document_id": str(rec.get("document_id", "")),
                "title": str(rec.get("title", "")),
                "source": str(rec.get("source", "")),
                "source_url": str(rec.get("source_url", "")),
                "category": rec_cat,
                "chunk_text": str(rec.get("chunk_text", "")),
                "excerpt": str(rec.get("chunk_text", ""))[:320],
                "similarity": round(sim, 4),
                "score": round(sim, 4),
            }
        )

    scored.sort(key=lambda item: item["similarity"], reverse=True)
    return scored[:top_k]


def _retrieve_from_postgres(
    *,
    db: Any,
    query_vector: list[float],
    top_k: int,
    category: str | None,
    similarity_threshold: float,
    models: tuple[Any, Any] | None = None,
) -> list[dict[str, Any]]:
    if models is not None:
        KnowledgeDocument, KnowledgeEmbedding = models
    else:
        from app.database.models import KnowledgeDocument, KnowledgeEmbedding

    distance_expr = KnowledgeEmbedding.embedding.cosine_distance(query_vector)
    stmt = (
        db.query(
            KnowledgeEmbedding.document_id,
            KnowledgeDocument.title,
            KnowledgeDocument.source,
            KnowledgeDocument.source_url,
            KnowledgeDocument.category,
            KnowledgeEmbedding.chunk_text,
            (1.0 - distance_expr).label("similarity"),
        )
        .join(KnowledgeDocument, KnowledgeEmbedding.document_id == KnowledgeDocument.id)
    )

    if isinstance(category, str) and category.strip():
        stmt = stmt.filter(KnowledgeDocument.category == category.strip().lower())

    rows = stmt.order_by(distance_expr.asc()).limit(max(top_k * 2, top_k)).all()

    results: list[dict[str, Any]] = []
    for row in rows:
        sim = float(row.similarity) if row.similarity is not None else 0.0
        if sim < similarity_threshold:
            continue
        results.append(
            {
                "document_id": str(row.document_id),
                "title": str(row.title),
                "source": str(row.source),
                "source_url": str(row.source_url or ""),
                "category": str(row.category),
                "chunk_text": str(row.chunk_text),
                "excerpt": str(row.chunk_text)[:320],
                "similarity": round(sim, 4),
                "score": round(sim, 4),
            }
        )
        if len(results) >= top_k:
            break
    return results


def retrieve_knowledge_with_status(
    query: str,
    *,
    db: Any | None = None,
    top_k: int | None = None,
    category: str | None = None,
    similarity_threshold: float | None = None,
    embedding_service: EmbeddingService | None = None,
    models: tuple[Any, Any] | None = None,
) -> dict[str, Any]:
    """Perform semantic vector retrieval and return explicit availability/error status."""
    cleaned_query = str(query or "").strip()
    if not cleaned_query:
        return {"results": [], "available": True, "error": None}

    effective_top_k = top_k if top_k is not None else get_default_top_k()
    effective_threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else get_default_similarity_threshold()
    )
    if effective_top_k <= 0:
        return {"results": [], "available": True, "error": None}

    embedder = embedding_service or get_embedding_service()
    try:
        query_vector = embedder.embed_text(cleaned_query)
    except Exception as exc:  # noqa: BLE001
        return {
            "results": [],
            "available": False,
            "error": f"Embedding model unavailable: {exc}",
        }

    owns_session = db is None
    session = db
    if session is None:
        try:
            from app.database.session import SessionLocal

            session = SessionLocal()
        except Exception as exc:  # noqa: BLE001
            return {
                "results": [],
                "available": False,
                "error": f"Vector database unavailable: {exc}",
            }

    try:
        results = _retrieve_from_postgres(
            db=session,
            query_vector=query_vector,
            top_k=effective_top_k,
            category=category,
            similarity_threshold=effective_threshold,
            models=models,
        )
        return {"results": results, "available": True, "error": None}
    except Exception as exc:  # noqa: BLE001
        return {
            "results": [],
            "available": False,
            "error": f"Vector retrieval failed: {exc}",
        }
    finally:
        if owns_session and session is not None:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass


def retrieve_relevant_knowledge(
    query: str,
    *,
    db: Any | None = None,
    top_k: int | None = None,
    category: str | None = None,
    similarity_threshold: float | None = None,
    embedding_service: EmbeddingService | None = None,
    models: tuple[Any, Any] | None = None,
) -> list[dict[str, Any]]:
    """Retrieve top-k semantically relevant knowledge chunks or an empty list on failure."""
    outcome = retrieve_knowledge_with_status(
        query,
        db=db,
        top_k=top_k,
        category=category,
        similarity_threshold=similarity_threshold,
        embedding_service=embedding_service,
        models=models,
    )
    return outcome["results"]

