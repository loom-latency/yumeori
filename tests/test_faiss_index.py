from __future__ import annotations

import sys
from types import ModuleType
from uuid import uuid4

import numpy as np
import numpy.typing as npt
import pytest

from yumeori.indexes import FaissIndex


class FakeBaseIndex:
    def __init__(self, dimensions: int) -> None:
        self.dimensions = dimensions


class FakeMappedIndex:
    def __init__(self, base_index: object) -> None:
        self.base_index = base_index
        self.vectors: dict[int, npt.NDArray[np.float32]] = {}

    @property
    def ntotal(self) -> int:
        return len(self.vectors)

    def add_with_ids(
        self,
        vectors: npt.NDArray[np.float32],
        ids: npt.NDArray[np.int64],
    ) -> None:
        for row, faiss_id in zip(vectors, ids, strict=True):
            self.vectors[int(faiss_id)] = row.astype(np.float32, copy=True)

    def remove_ids(self, ids: npt.NDArray[np.int64]) -> int:
        removed = 0
        for faiss_id in ids:
            if self.vectors.pop(int(faiss_id), None) is not None:
                removed += 1
        return removed

    def search(
        self,
        queries: npt.NDArray[np.float32],
        k: int,
    ) -> tuple[npt.NDArray[np.float32], npt.NDArray[np.int64]]:
        entry_ids = list(self.vectors)
        matrix = np.stack([self.vectors[entry_id] for entry_id in entry_ids])
        scores = matrix @ queries[0]
        order = np.argsort(scores)[::-1][:k]
        selected_scores = [float(scores[int(index)]) for index in order]
        selected_ids = [entry_ids[int(index)] for index in order]
        return (
            np.asarray([selected_scores], dtype=np.float32),
            np.asarray([selected_ids], dtype=np.int64),
        )


def test_faiss_indexはcustom_idで検索と削除ができる(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = ModuleType("faiss")
    module.__dict__["IndexFlatIP"] = FakeBaseIndex
    module.__dict__["IndexIDMap2"] = FakeMappedIndex
    monkeypatch.setitem(sys.modules, "faiss", module)
    index = FaissIndex(3)
    first_entry_id = uuid4()
    second_entry_id = uuid4()

    index.add(np.asarray([1.0, 0.0, 0.0], dtype=np.float32), first_entry_id)
    index.add(np.asarray([0.0, 1.0, 0.0], dtype=np.float32), second_entry_id)
    first_results = index.search(np.asarray([1.0, 0.0, 0.0], dtype=np.float32), 2)
    index.remove(first_entry_id)
    second_results = index.search(np.asarray([1.0, 0.0, 0.0], dtype=np.float32), 1)

    assert index.count == 1
    assert first_results[0][0] == first_entry_id
    assert abs(first_results[0][1] - 1.0) < 1e-9
    assert second_results == [(second_entry_id, 0.0)]
