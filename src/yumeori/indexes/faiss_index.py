from __future__ import annotations

from importlib import import_module
from typing import Protocol, cast
from uuid import UUID

import numpy as np
import numpy.typing as npt

from yumeori.embeddings.toy import FloatVector


class _FaissMappedIndex(Protocol):
    @property
    def ntotal(self) -> int: ...

    def add_with_ids(self, vectors: FloatVector, ids: npt.NDArray[np.int64]) -> None: ...

    def remove_ids(self, ids: npt.NDArray[np.int64]) -> int: ...

    def search(
        self,
        queries: FloatVector,
        k: int,
    ) -> tuple[object, object]: ...


class _IndexFlatIpFactory(Protocol):
    def __call__(self, dimensions: int) -> object: ...


class _IndexIdMapFactory(Protocol):
    def __call__(self, base_index: object) -> _FaissMappedIndex: ...


class _FaissModule(Protocol):
    IndexFlatIP: _IndexFlatIpFactory
    IndexIDMap2: _IndexIdMapFactory


class FaissIndex:
    def __init__(self, dimensions: int) -> None:
        if dimensions <= 0:
            msg = "dimensions must be positive"
            raise ValueError(msg)
        module = cast(_FaissModule, _import_faiss())
        flat_factory = module.IndexFlatIP
        map_factory = module.IndexIDMap2
        self._dimensions = dimensions
        self._index = map_factory(flat_factory(dimensions))
        self._uuid_to_faiss_id: dict[UUID, int] = {}
        self._faiss_id_to_uuid: dict[int, UUID] = {}
        self._next_faiss_id = 1

    @property
    def count(self) -> int:
        return len(self._faiss_id_to_uuid)

    def add(self, vector: FloatVector, entry_id: UUID) -> None:
        self._validate_shape(vector)
        if entry_id in self._uuid_to_faiss_id:
            self.remove(entry_id)

        faiss_id = self._next_faiss_id
        self._next_faiss_id += 1
        vectors = np.ascontiguousarray(vector.reshape(1, self._dimensions), dtype=np.float32)
        ids = np.asarray([faiss_id], dtype=np.int64)
        self._index.add_with_ids(vectors, ids)
        self._uuid_to_faiss_id[entry_id] = faiss_id
        self._faiss_id_to_uuid[faiss_id] = entry_id

    def remove(self, entry_id: UUID) -> None:
        faiss_id = self._uuid_to_faiss_id.get(entry_id)
        if faiss_id is None:
            return
        ids = np.asarray([faiss_id], dtype=np.int64)
        self._index.remove_ids(ids)
        self._uuid_to_faiss_id.pop(entry_id, None)
        self._faiss_id_to_uuid.pop(faiss_id, None)

    def search(self, vector: FloatVector, k: int) -> list[tuple[UUID, float]]:
        self._validate_shape(vector)
        if k <= 0 or not self._faiss_id_to_uuid:
            return []

        query = np.ascontiguousarray(vector.reshape(1, self._dimensions), dtype=np.float32)
        scores_raw, ids_raw = self._index.search(query, min(k, self.count))
        scores = np.asarray(scores_raw, dtype=np.float32)
        ids = np.asarray(ids_raw, dtype=np.int64)
        if scores.shape != ids.shape or scores.ndim != 2:
            msg = "faiss search result shape mismatch"
            raise ValueError(msg)

        results: list[tuple[UUID, float]] = []
        for faiss_id, score in zip(ids[0], scores[0], strict=True):
            if int(faiss_id) < 0:
                continue
            entry_id = self._faiss_id_to_uuid.get(int(faiss_id))
            if entry_id is not None:
                results.append((entry_id, float(score)))
        return results

    def _validate_shape(self, vector: FloatVector) -> None:
        if vector.shape != (self._dimensions,):
            msg = f"vector shape must be ({self._dimensions},)"
            raise ValueError(msg)


def _import_faiss() -> object:
    try:
        return import_module("faiss")
    except ImportError as error:
        msg = "faiss-cpu extra is required for FaissIndex"
        raise RuntimeError(msg) from error
