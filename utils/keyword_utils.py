import logging
import re

logger = logging.getLogger(__name__)


def normalize_title(title: str) -> str:
    """Normalise a project title by lowercasing, collapsing whitespace, and stripping punctuation.

    Args:
        title: The raw project title.

    Returns:
        The normalis            semantic_similarity=result["semantic_similarity"],
ed title string.
    """
    if not title:
        return ""
    normalized = title.strip().lower()
    normalized = " ".join(normalized.split())
    normalized = normalized.rstrip(".,;:!?-'\"")
    normalized = normalized.replace(" - ", " - ")
    return normalized


def normalize_keywords(raw_keywords: str | list[str]) -> list[str]:
    """Normalise keywords from a comma/semicolon/pipe-separated string or list.

    Args:
        raw_keywords: A string of delimited keywords or a list of keyword strings.

    Returns:
        A deduplicated list of lowercased, stripped keywords.
    """
    if isinstance(raw_keywords, list):
        return _normalize_keyword_list(raw_keywords)

    if not raw_keywords or not raw_keywords.strip():
        return []

    text = raw_keywords.strip()
    parts = re.split(r"\s*[,;|/]\s*", text)

    return _normalize_keyword_list(parts)


def _normalize_keyword_list(keywords: list[str]) -> list[str]:
    """Normalise a list of keyword strings: strip, deduplicate, and lowercase.

    Args:
        keywords: List of raw keyword strings.

    Returns:
        Cleaned and deduplicated keyword list.
    """
    seen = set()
    result = []
    for kw in keywords:
        kw = kw.strip().strip(".,;:!?'\"").strip()
        if not kw:
            continue
        lower = kw.lower()
        if lower not in seen and len(lower) > 1:
            seen.add(lower)
            result.append(lower)
    return result


def build_embedding_text(title: str, keywords: list[str]) -> str:
    """Build a combined text string from a title and keyword list for embedding.

    Args:
        title: The project title.
        keywords: List of keyword strings.

    Returns:
        A formatted string combining title and keywords.
    """
    kw_str = ", ".join(keywords) if keywords else ""
    if kw_str:
        return f"Title: {title}\nKeywords: {kw_str}"
    return title
