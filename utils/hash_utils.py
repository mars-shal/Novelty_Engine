import hashlib
import logging

logger = logging.getLogger(__name__)


def hash_file(file_path: str, algorithm: str = "sha256") -> str:
    """Compute the hash of a file's contents.

    Args:
        file_path: Path to the file to hash.
        algorithm: Hash algorithm to use (default: sha256).

    Returns:
        Hexadecimal digest of the file contents.

    Raises:
        RuntimeError: If the file cannot be read or hashing fails.
    """
    h = hashlib.new(algorithm)
    try:
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                h.update(chunk)
        digest = h.hexdigest()
        logger.debug("File hash (%s) for '%s': %s", algorithm, file_path, digest)
        return digest
    except Exception as e:
        raise RuntimeError(f"Failed to hash file '{file_path}': {e}")


def hash_text(text: str, algorithm: str = "sha256") -> str:
    """Compute the hash of a text string.

    Args:
        text: The text to hash.
        algorithm: Hash algorithm to use (default: sha256).

    Returns:
        Hexadecimal digest of the text.
    """
    return hashlib.new(algorithm, text.encode("utf-8")).hexdigest()


def hash_title(title: str) -> str:
    """Compute a consistent hash for a project title after normalisation.

    Args:
        title: The project title.

    Returns:
        Hexadecimal digest of the normalised title.
    """
    normalized = title.strip().lower()
    normalized = " ".join(normalized.split())
    normalized = normalized.rstrip(".,;:!?")
    return hash_text(normalized)
