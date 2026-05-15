import logging
import os
import pathlib
import shutil
import urllib.request

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

logger = logging.getLogger(__name__)

MODEL_REPO = "qdrant/bge-small-en-v1.5-onnx-q"
HF_BASE = "https://huggingface.co"
FILES = ["model_optimized.onnx", "tokenizer.json", "config.json"]
CACHE_DIR = pathlib.Path("/tmp/embedding_model")


def _ensure_model_files() -> pathlib.Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        dest = CACHE_DIR / name
        if not dest.exists():
            url = f"{HF_BASE}/{MODEL_REPO}/resolve/main/{name}"
            logger.info("Downloading %s ...", url)
            urllib.request.urlretrieve(url, dest)
    return CACHE_DIR


class Vectoriser:
    """Generates embeddings using a local ONNX model (no external API needed)."""

    def __init__(self):
        model_dir = _ensure_model_files()
        model_path = str(model_dir / "model_optimized.onnx")
        tokenizer_path = str(model_dir / "tokenizer.json")

        self._session = ort.InferenceSession(
            model_path, providers=["CPUExecutionProvider"]
        )
        self._tokenizer = Tokenizer.from_file(tokenizer_path)
        self._tokenizer.enable_padding(pad_id=0, length=512)
        self._tokenizer.enable_truncation(max_length=512)
        self._max_len = 512

        self._input_names = [inp.name for inp in self._session.get_inputs()]
        self._output_names = [out.name for out in self._session.get_outputs()]

    def _mean_pool(self, hidden: np.ndarray, attention_mask: np.ndarray) -> np.ndarray:
        mask = attention_mask.astype(np.float32)[:, :, np.newaxis]
        return (hidden * mask).sum(axis=1) / mask.sum(axis=1).clip(min=1e-9)

    def _normalize(self, vec: np.ndarray) -> np.ndarray:
        norm = np.linalg.norm(vec, axis=1, keepdims=True)
        return vec / norm.clip(min=1e-9)

    def _encode(self, text: str | list[str]) -> list[float] | list[list[float]]:
        single = isinstance(text, str)
        texts = [text] if single else text

        tokens = self._tokenizer.encode_batch(texts)
        input_ids = np.array([t.ids for t in tokens], dtype=np.int64)
        attention_mask = np.array([t.attention_mask for t in tokens], dtype=np.int64)

        seq_len = input_ids.shape[1]
        feed: dict[str, np.ndarray] = {}
        for name in self._input_names:
            if name == "input_ids":
                feed[name] = input_ids
            elif name == "attention_mask":
                feed[name] = attention_mask
            else:
                feed[name] = np.zeros((len(texts), seq_len), dtype=np.int64)

        outputs = self._session.run(self._output_names, feed)
        last_hidden = outputs[0]

        pooled = self._mean_pool(last_hidden, attention_mask)
        normalized = self._normalize(pooled)

        result = normalized.tolist()
        return result[0] if single else result

    def embed(self, text: str) -> list[float]:
        try:
            return self._encode(text)
        except Exception as e:
            raise RuntimeError(f"Failed to embed text: {e}")

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        try:
            return self._encode(texts)
        except Exception as e:
            raise RuntimeError(f"Failed to embed batch: {e}")
