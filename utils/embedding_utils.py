import logging
from typing import Callable

from utils.cache_utils import get_cache
from utils.hash_utils import hash_text
from utils.keyword_utils import build_embedding_text
from utils.vectoriser import Vectoriser

logger = logging.getLogger(__name__)

_vectoriser: Vectoriser | None = None


def get_embedding_function() -> Callable[[str], list[float]]:
    """Return a default embedding function using the Vectoriser model.

    Returns:
        A callable that takes a string and returns a list of floats.
    """
    global _vectoriser
    if _vectoriser is None:
        _vectoriser = Vectoriser()
    return _vectoriser.embed


def embed_text(text: str, embed_fn: Callable[[str], list[float]] | None = None) -> list[float]:
    """Generate an embedding vector for a text string, with cache support.

    Args:
        text: The text to embed.
        embed_fn: Optional embedding function; defaults to Vectoriser().embed.

    Returns:
        The embedding vector as a list of floats.
    """
    if embed_fn is None:
        embed_fn = get_embedding_function()

    text_hash = hash_text(text)
    cache = get_cache()
    cache_key = f"embed:{text_hash}"
    cached = cache.get(cache_key)
    if cached is not None:
        logger.debug("Embedding cache hit for text hash: %s", text_hash)
        return cached

    logger.debug("Generating embedding for text (%d chars)...", len(text))
    embedding = embed_fn(text)
    cache.set(cache_key, embedding)
    return embedding


def embed_project_record(
    record: dict,
    embed_fn: Callable[[str], list[float]] | None = None,
) -> dict:
    """Generate title, keyword, and combined embeddings for a project record.

    Args:
        record: A dictionary containing 'title' and optionally 'keywords'.
        embed_fn: Optional embedding function; defaults to Vectoriser().embed.

    Returns:
        The record dict augmented with 'title_embedding', 'keyword_embedding',
        and 'combined_embedding' keys.
    """
    if embed_fn is None:
        embed_fn = get_embedding_function()

    title = record.get("title", "")
    keywords = record.get("keywords", [])

    title_embedding = embed_text(title, embed_fn)
    keyword_text = ", ".join(keywords) if keywords else ""
    keyword_embedding = embed_text(keyword_text, embed_fn) if keyword_text else title_embedding
    combined_text = build_embedding_text(title, keywords)
    combined_embedding = embed_text(combined_text, embed_fn)

    record["title_embedding"] = title_embedding
    record["keyword_embedding"] = keyword_embedding
    record["combined_embedding"] = combined_embedding
    return record


def embed_batch(
    records: list[dict],
    embed_fn: Callable[[str], list[float]] | None = None,
) -> list[dict]:
    """Generate embeddings for a batch of project records.

    Args:
        records: List of project record dicts.
        embed_fn: Optional embedding function.

    Returns:
        List of record dicts augmented with embedding keys.
    """
    return [embed_project_record(r, embed_fn) for r in records]
