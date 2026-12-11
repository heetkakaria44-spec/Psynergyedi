"""Knowledge base discovery, validation, cleaning, and chunking for RAG."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DEFAULT_KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "resources" / "knowledge"
REQUIRED_KNOWLEDGE_FIELDS = ("id", "title", "category", "source", "source_url", "content")


def clean_text(text: str) -> str:
    """Normalise line endings, collapse excessive whitespace, and strip control characters."""
    if not isinstance(text, str):
        return ""
    # Remove non-printable control characters except newline and tab
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = [re.sub(r"[ \t]+", " ", p).strip() for p in re.split(r"\n{2,}", cleaned)]
    non_empty = [p for p in paragraphs if p]
    return "\n\n".join(non_empty)


def chunk_text(
    text: str,
    *,
    chunk_size_words: int = 240,
    overlap_words: int = 40,
    metadata: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Split text into overlapping word-bounded chunks while preserving paragraphs."""
    if chunk_size_words <= 0:
        raise ValueError("chunk_size_words must be positive.")
    if overlap_words < 0 or overlap_words >= chunk_size_words:
        raise ValueError("overlap_words must be >= 0 and < chunk_size_words.")

    cleaned = clean_text(text)
    if not cleaned:
        return []

    paragraphs = [p.strip() for p in cleaned.split("\n\n") if p.strip()]
    base_meta = dict(metadata) if isinstance(metadata, dict) else {}

    # Build word segments while respecting paragraph boundaries when possible
    chunks_words: list[list[str]] = []
    current_words: list[str] = []

    for para in paragraphs:
        para_words = para.split()
        if not para_words:
            continue

        if len(para_words) <= chunk_size_words:
            if len(current_words) + len(para_words) <= chunk_size_words:
                current_words.extend(para_words)
            else:
                if current_words:
                    chunks_words.append(current_words)
                overlap = current_words[-overlap_words:] if overlap_words > 0 and current_words else []
                # Ensure overlap + new paragraph still stays bounded when possible
                if len(overlap) + len(para_words) <= chunk_size_words:
                    current_words = overlap + para_words
                else:
                    current_words = list(para_words)
        else:
            # Long single paragraph: flush current, then slide window
            if current_words:
                chunks_words.append(current_words)
                current_words = []
            step = chunk_size_words - overlap_words
            for start in range(0, len(para_words), step):
                window = para_words[start : start + chunk_size_words]
                if window:
                    chunks_words.append(window)
                if start + chunk_size_words >= len(para_words):
                    break
            if chunks_words:
                tail = chunks_words[-1]
                current_words = tail[-overlap_words:] if overlap_words > 0 else []

    if current_words:
        # Avoid trailing tiny duplicate-only chunk if it is entirely covered by previous chunk
        if not chunks_words or current_words != chunks_words[-1][-(len(current_words)) :]:
            chunks_words.append(current_words)

    results: list[dict[str, Any]] = []
    seen_texts: set[str] = set()
    for idx, words in enumerate(chunks_words):
        chunk_str = " ".join(words).strip()
        if not chunk_str or chunk_str in seen_texts:
            continue
        seen_texts.add(chunk_str)
        chunk_meta = dict(base_meta)
        chunk_meta["chunk_index"] = len(results)
        chunk_meta["word_count"] = len(words)
        results.append(
            {
                "chunk_index": len(results),
                "chunk_text": chunk_str,
                "metadata": chunk_meta,
            }
        )
    return results


def validate_knowledge_document(doc: Any, *, origin: str = "<memory>") -> dict[str, Any]:
    """Validate and normalise a parsed knowledge document dictionary."""
    if not isinstance(doc, dict):
        raise ValueError(f"Knowledge document in {origin} must be a JSON object.")

    for field in REQUIRED_KNOWLEDGE_FIELDS:
        value = doc.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Knowledge document in {origin} missing required field '{field}'.")

    cleaned_content = clean_text(doc["content"])
    if not cleaned_content:
        raise ValueError(f"Knowledge document in {origin} has empty content after cleaning.")

    raw_meta = doc.get("metadata")
    metadata = dict(raw_meta) if isinstance(raw_meta, dict) else {}
    metadata.setdefault("language", "en")
    metadata.setdefault("document_type", "wellness_guide")
    metadata["external_id"] = doc["id"].strip()

    return {
        "id": doc["id"].strip(),
        "title": doc["title"].strip(),
        "category": doc["category"].strip().lower(),
        "source": doc["source"].strip(),
        "source_url": doc["source_url"].strip(),
        "content": cleaned_content,
        "metadata": metadata,
    }


def _parse_markdown_knowledge(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    meta: dict[str, str] = {}
    body_start = 0

    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                body_start = i + 1
                break
            if ":" in lines[i]:
                k, v = lines[i].split(":", 1)
                meta[k.strip().lower()] = v.strip().strip('"').strip("'")

    content = "\n".join(lines[body_start:]).strip()
    return {
        "id": meta.get("id", path.stem),
        "title": meta.get("title", path.stem.replace("_", " ").title()),
        "category": meta.get("category", "general"),
        "source": meta.get("source", ""),
        "source_url": meta.get("source_url", ""),
        "content": content,
        "metadata": {"language": meta.get("language", "en"), "document_type": "markdown_guide"},
    }


def load_knowledge_documents(
    knowledge_dir: Path | str | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Discover, parse, validate, and deduplicate knowledge documents."""
    directory = Path(knowledge_dir) if knowledge_dir else DEFAULT_KNOWLEDGE_DIR
    if not directory.exists() or not directory.is_dir():
        return [], [f"Knowledge directory does not exist: {directory}"]

    documents: list[dict[str, Any]] = []
    errors: list[str] = []
    seen_ids: set[str] = set()

    files = sorted(
        p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in {".json", ".md"}
    )
    for file_path in files:
        try:
            if file_path.suffix.lower() == ".json":
                parsed = json.loads(file_path.read_text(encoding="utf-8"))
                items = parsed if isinstance(parsed, list) else [parsed]
            else:
                items = [_parse_markdown_knowledge(file_path)]

            for item in items:
                validated = validate_knowledge_document(item, origin=file_path.name)
                if validated["id"] in seen_ids:
                    errors.append(f"Duplicate knowledge document id '{validated['id']}' in {file_path.name}.")
                    continue
                seen_ids.add(validated["id"])
                documents.append(validated)
        except Exception as exc:  # noqa: BLE001 - report per-file ingestion error clearly
            errors.append(f"{file_path.name}: {exc}")

    return documents, errors

