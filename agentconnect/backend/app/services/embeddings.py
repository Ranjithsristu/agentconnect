"""Text embedders behind one interface.

* SentenceTransformerEmbedder - real semantic embeddings (if the package + model are available).
* NgramEmbedder - stateless character n-gram hashing vectors. This is a *lexical* fallback: it handles
  spelling variants/partial words, but it does NOT understand synonyms. The API reports which one is active.
"""
import logging
from typing import Protocol

import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

log = logging.getLogger(__name__)


class Embedder(Protocol):
    name: str
    is_semantic: bool
    low: float   # cosine similarity treated as "unrelated" (maps to score 0)
    high: float  # cosine similarity treated as "strongly related" (maps to score 1)

    def encode(self, texts: list[str]) -> np.ndarray: ...


class NgramEmbedder:
    name = "ngram-hashing (fallback, lexical)"
    is_semantic = False
    low, high = 0.08, 0.40

    def __init__(self) -> None:
        self._vec = HashingVectorizer(analyzer="char_wb", ngram_range=(3, 5), n_features=2**14,
                                      alternate_sign=False, norm="l2")

    def encode(self, texts: list[str]) -> np.ndarray:
        return self._vec.transform(texts).toarray()


class SentenceTransformerEmbedder:
    is_semantic = True
    low, high = 0.15, 0.60

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # lazy: heavy import

        self._model = SentenceTransformer(model_name)
        self.name = f"sentence-transformers:{model_name}"

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False))


_cached: Embedder | None = None


def get_embedder(backend: str = "auto", model_name: str = "all-MiniLM-L6-v2") -> Embedder:
    """Return the process-wide embedder, falling back to n-grams if transformers are unavailable."""
    global _cached
    if _cached is not None:
        return _cached
    if backend in ("auto", "sentence-transformers"):
        try:
            _cached = SentenceTransformerEmbedder(model_name)
            return _cached
        except Exception as exc:  # ImportError, download/network errors, ...
            log.warning("Sentence-Transformers unavailable (%s); using n-gram fallback embedder.", exc)
    _cached = NgramEmbedder()
    return _cached


def reset_embedder() -> None:
    global _cached
    _cached = None
