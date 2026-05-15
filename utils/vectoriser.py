from fastembed import TextEmbedding


class Vectoriser:
    """Wraps a text embedding model to produce vector embeddings."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5"):
        """Initialise the embedding model.

        Args:
            model_name: Name of the FastEmbed model to load.

        Raises:
            RuntimeError: If the model fails to load.
        """
        try:
            self._model = TextEmbedding(model_name=model_name, cache_dir="/tmp/fastembed_cache")
        except Exception as e:
            raise RuntimeError(f"Failed to load embedding model '{model_name}': {e}")

    def embed(self, text: str) -> list[float]:
        """Embed a single text string.

        Args:
            text: The input text.

        Returns:
            A list of floats representing the embedding vector.

        Raises:
            RuntimeError: If embedding fails.
        """
        try:
            return list(self._model.embed(text))[0].tolist()
        except Exception as e:
            raise RuntimeError(f"Failed to embed text: {e}")

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of text strings.

        Args:
            texts: List of input texts.

        Returns:
            A list of embedding vectors, one per input text.

        Raises:
            RuntimeError: If batch embedding fails.
        """
        try:
            return [list(e) for e in self._model.embed(texts)]
        except Exception as e:
            raise RuntimeError(f"Failed to embed batch: {e}")
