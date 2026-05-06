from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import ClassVar
from uuid import uuid4

import numpy as np
import numpy.typing as npt
import pytest

from yumeori.runtime_factory import RuntimeFactoryConfig, build_runtime


class FakeSentenceTransformer:
    init_calls: ClassVar[list[tuple[str, str | None]]] = []

    def __init__(self, model_name_or_path: str, device: str | None = None) -> None:
        self.init_calls.append((model_name_or_path, device))

    def get_embedding_dimension(self) -> int:
        return 3

    def encode(
        self,
        sentences: list[str],
        *,
        normalize_embeddings: bool,
        convert_to_numpy: bool,
    ) -> npt.NDArray[np.float32]:
        if not normalize_embeddings or not convert_to_numpy:
            msg = "embedding must request normalized NumPy vectors"
            raise ValueError(msg)
        return np.asarray([[1.0, 0.0, 0.0] for _sentence in sentences], dtype=np.float32)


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
        scores = np.zeros((queries.shape[0], k), dtype=np.float32)
        ids = np.full((queries.shape[0], k), -1, dtype=np.int64)
        return scores, ids


def test_build_runtimeはsentence_transformer_backendを選べる(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sentence_module = ModuleType("sentence_transformers")
    sentence_module.__dict__["SentenceTransformer"] = FakeSentenceTransformer
    faiss_module = ModuleType("faiss")
    faiss_module.__dict__["IndexFlatIP"] = FakeBaseIndex
    faiss_module.__dict__["IndexIDMap2"] = FakeMappedIndex
    monkeypatch.setitem(sys.modules, "sentence_transformers", sentence_module)
    monkeypatch.setitem(sys.modules, "faiss", faiss_module)
    FakeSentenceTransformer.init_calls = []
    log_dir = Path("test-output") / f"runtime-factory-heavy-{uuid4().hex}"
    now = datetime(2026, 1, 1, tzinfo=UTC)

    runtime = build_runtime(
        RuntimeFactoryConfig(
            log_dir=log_dir,
            now=now,
            seed_memory="pressure low recovery low valence positive",
            spontaneous_rate=0.0,
            embedding_backend="sentence-transformer",
            embedding_model="fake-model",
            embedding_device="cpu",
        )
    )
    result = runtime.run_once(now)

    assert len(result.events) == 2
    assert FakeSentenceTransformer.init_calls == [("fake-model", "cpu")]
