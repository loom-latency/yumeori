from __future__ import annotations

from uuid import UUID

import numpy as np

from yumeori.embeddings.toy import FloatVector


class NumpyLinearSearch:
    def __init__(self, dimensions: int) -> None:
        if dimensions <= 0:
            msg = "dimensions must be positive"
            raise ValueError(msg)
        self._dimensions = dimensions
        self._vectors: dict[UUID, FloatVector] = {}

    @property
    def count(self) -> int:
        return len(self._vectors)

    def add(self, vector: FloatVector, entry_id: UUID) -> None:
        self._validate_shape(vector)
        self._vectors[entry_id] = vector.astype(np.float32, copy=True)

    def remove(self, entry_id: UUID) -> None:
        self._vectors.pop(entry_id, None)

    def search(self, vector: FloatVector, k: int) -> list[tuple[UUID, float]]:
        self._validate_shape(vector)
        if k <= 0 or not self._vectors:
            return []

        entry_ids = list(self._vectors)
        matrix = np.stack([self._vectors[entry_id] for entry_id in entry_ids])
        scores = matrix @ vector
        order = np.argsort(scores)[::-1][:k]
        return [(entry_ids[int(index)], float(scores[int(index)])) for index in order]

    def _validate_shape(self, vector: FloatVector) -> None:
        if vector.shape != (self._dimensions,):
            msg = f"vector shape must be ({self._dimensions},)"
            raise ValueError(msg)
