"""Semantic embedding generation using sentence-transformers/all-MiniLM-L6-v2."""

from __future__ import annotations

import os
import threading
from typing import Any

import numpy as np

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EXPECTED_EMBEDDING_DIM = 384

_MODEL_LOCK = threading.Lock()
_CACHED_MODELS: dict[str, Any] = {}
_LOAD_ERRORS: dict[str, str] = {}


def get_embedding_model_name() -> str:
    env_val = os.getenv("EMBEDDING_MODEL")
    if env_val is not None and env_val.strip():
        return env_val.strip()
    try:
        from app.core.config import get_settings

        configured = (get_settings().embedding_model or "").strip()
        if configured:
            return configured
    except Exception:  # noqa: BLE001
        pass
    return DEFAULT_EMBEDDING_MODEL


def _normalise_vector(vec: np.ndarray) -> np.ndarray:
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr


def _validate_embedding_dim(vector: list[float], expected_dim: int = EXPECTED_EMBEDDING_DIM) -> list[float]:
    if len(vector) != expected_dim:
        raise ValueError(
            f"Embedding dimension mismatch: expected {expected_dim}, got {len(vector)}."
        )
    return vector


class EmbeddingService:
    """Lazy-loaded semantic embedding generator with dimension validation."""

    def __init__(
        self,
        model_name: str | None = None,
        model_instance: Any | None = None,
        expected_dim: int = EXPECTED_EMBEDDING_DIM,
    ) -> None:
        self.model_name = model_name or get_embedding_model_name()
        self.expected_dim = expected_dim
        self._injected_model = model_instance

    def _get_model(self) -> Any:
        if self._injected_model is not None:
            return self._injected_model

        with _MODEL_LOCK:
            if self.model_name in _CACHED_MODELS:
                return _CACHED_MODELS[self.model_name]
            try:
                from sentence_transformers import SentenceTransformer

                model = SentenceTransformer(self.model_name, device="cpu")
                _CACHED_MODELS[self.model_name] = model
                _LOAD_ERRORS.pop(self.model_name, None)
                return model
            except Exception as exc:  # noqa: BLE001 - capture exact load failure
                _LOAD_ERRORS[self.model_name] = f"{type(exc).__name__}: {exc}"
                raise RuntimeError(
                    f"Failed to load embedding model '{self.model_name}': {exc}"
                ) from exc

    def is_available(self, *, attempt_load: bool = False) -> dict[str, Any]:
        """Report embedding model availability without faking readiness."""
        if self._injected_model is not None:
            return {
                "available": True,
                "loaded": True,
                "model": self.model_name,
                "dimension": self.expected_dim,
                "error": None,
            }
        if self.model_name in _CACHED_MODELS:
            return {
                "available": True,
                "loaded": True,
                "model": self.model_name,
                "dimension": self.expected_dim,
                "error": None,
            }
        if attempt_load:
            try:
                self._get_model()
                return {
                    "available": True,
                    "loaded": True,
                    "model": self.model_name,
                    "dimension": self.expected_dim,
                    "error": None,
                }
            except RuntimeError as exc:
                return {
                    "available": False,
                    "loaded": False,
                    "model": self.model_name,
                    "dimension": self.expected_dim,
                    "error": str(exc),
                }
        return {
            "available": self.model_name not in _LOAD_ERRORS,
            "loaded": False,
            "model": self.model_name,
            "dimension": self.expected_dim,
            "error": _LOAD_ERRORS.get(self.model_name),
        }

    def embed_text(self, text: str) -> list[float]:
        """Generate a normalised 384-d semantic embedding for a single query or passage."""
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Input text for embedding must be a non-empty string.")
        vectors = self.embed_batch([text.strip()])
        return vectors[0]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate normalised 384-d semantic embeddings for a batch of texts."""
        if not isinstance(texts, list) or not texts:
            raise ValueError("texts must be a non-empty list of strings.")

        cleaned = [str(t).strip() for t in texts]
        if any(not t for t in cleaned):
            raise ValueError("All texts in embedding batch must be non-empty.")

        model = self._get_model()
        raw_embeddings = model.encode(
            cleaned,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        arr = np.asarray(raw_embeddings, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)

        results: list[list[float]] = []
        for row in arr:
            normed = _normalise_vector(row)
            vec_list = [float(x) for x in normed.tolist()]
            results.append(_validate_embedding_dim(vec_list, self.expected_dim))
        return results


_DEFAULT_SERVICE: EmbeddingService | None = None


def get_embedding_service() -> EmbeddingService:
    global _DEFAULT_SERVICE
    if _DEFAULT_SERVICE is None:
        _DEFAULT_SERVICE = EmbeddingService()
    return _DEFAULT_SERVICE

