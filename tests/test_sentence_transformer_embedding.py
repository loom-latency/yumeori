from __future__ import annotations

import sys
from types import ModuleType
from typing import ClassVar

import numpy as np
import numpy.typing as npt
import pytest

from yumeori.embeddings import SentenceTransformerEmbedding


class FakeSentenceTransformer:
    init_calls: ClassVar[list[tuple[str, str | None]]] = []
    encode_calls: ClassVar[list[tuple[list[str], bool, bool]]] = []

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
        self.encode_calls.append((sentences, normalize_embeddings, convert_to_numpy))
        return np.asarray([[0.6, 0.8, 0.0]], dtype=np.float32)


def test_sentence_transformer_embeddingは正規化指定でfloat32を返す(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = ModuleType("sentence_transformers")
    module.__dict__["SentenceTransformer"] = FakeSentenceTransformer
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    FakeSentenceTransformer.init_calls = []
    FakeSentenceTransformer.encode_calls = []

    embedding = SentenceTransformerEmbedding("fake-model", device="cpu")
    vector = embedding.embed("quiet maintenance")

    assert embedding.dim == 3
    assert vector.dtype == np.float32
    np.testing.assert_allclose(
        vector,
        np.asarray([0.6, 0.8, 0.0], dtype=np.float32),
        rtol=0.0,
        atol=1e-6,
    )
    assert FakeSentenceTransformer.init_calls == [("fake-model", "cpu")]
    assert FakeSentenceTransformer.encode_calls == [(["quiet maintenance"], True, True)]
