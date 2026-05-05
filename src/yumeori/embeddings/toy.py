from __future__ import annotations

import hashlib
import re
from typing import Final

import numpy as np
import numpy.typing as npt

FloatVector = npt.NDArray[np.float32]

TOKEN_PATTERN: Final[re.Pattern[str]] = re.compile(r"\w+")
EPSILON: Final[float] = 1e-9


class ToyEmbedding:
    def __init__(self, dimensions: int = 128) -> None:
        if dimensions <= 0:
            msg = "dimensions must be positive"
            raise ValueError(msg)
        self._dimensions = dimensions
        self._token_vectors: dict[str, FloatVector] = {}

    @property
    def dim(self) -> int:
        return self._dimensions

    def embed(self, text: str) -> FloatVector:
        tokens = TOKEN_PATTERN.findall(text.lower())
        if not tokens:
            return np.zeros(self._dimensions, dtype=np.float32)

        vectors = [self._token_vector(token) for token in tokens]
        stacked = np.stack(vectors).astype(np.float32, copy=False)
        mean_vector = np.mean(stacked, axis=0).astype(np.float32, copy=False)
        return self._normalize(mean_vector)

    def _token_vector(self, token: str) -> FloatVector:
        cached = self._token_vectors.get(token)
        if cached is not None:
            return cached

        seed = int.from_bytes(hashlib.sha256(token.encode("utf-8")).digest()[:8], "big")
        rng = np.random.default_rng(seed)
        vector = rng.standard_normal(self._dimensions).astype(np.float32, copy=False)
        normalized = self._normalize(vector)
        self._token_vectors[token] = normalized
        return normalized

    def _normalize(self, vector: FloatVector) -> FloatVector:
        norm = float(np.linalg.norm(vector))
        if norm <= EPSILON:
            return np.zeros(self._dimensions, dtype=np.float32)
        return (vector / norm).astype(np.float32, copy=False)
