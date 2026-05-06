from __future__ import annotations

from importlib import import_module
from typing import Protocol, cast, overload

import numpy as np

from yumeori.embeddings.toy import FloatVector


class _SentenceTransformerModel(Protocol):
    def encode(
        self,
        sentences: list[str],
        *,
        normalize_embeddings: bool,
        convert_to_numpy: bool,
    ) -> object: ...

    def get_embedding_dimension(self) -> int | None: ...


class _SentenceTransformerFactory(Protocol):
    @overload
    def __call__(self, model_name_or_path: str) -> _SentenceTransformerModel: ...

    @overload
    def __call__(
        self,
        model_name_or_path: str,
        *,
        device: str,
    ) -> _SentenceTransformerModel: ...


class _SentenceTransformersModule(Protocol):
    SentenceTransformer: _SentenceTransformerFactory


class SentenceTransformerEmbedding:
    def __init__(self, model_name_or_path: str, device: str | None = None) -> None:
        module = cast(_SentenceTransformersModule, _import_sentence_transformers())
        factory = module.SentenceTransformer
        if device is None:
            self._model = factory(model_name_or_path)
        else:
            self._model = factory(model_name_or_path, device=device)

        dimension = self._model.get_embedding_dimension()
        if dimension is None or dimension <= 0:
            msg = "embedding dimension must be positive"
            raise ValueError(msg)
        self._dimensions = dimension

    @property
    def dim(self) -> int:
        return self._dimensions

    def embed(self, text: str) -> FloatVector:
        encoded = self._model.encode(
            [text],
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        matrix = np.asarray(encoded, dtype=np.float32)
        if matrix.shape != (1, self._dimensions):
            msg = f"encoded shape must be (1, {self._dimensions})"
            raise ValueError(msg)
        return matrix[0].astype(np.float32, copy=True)


def _import_sentence_transformers() -> object:
    try:
        return import_module("sentence_transformers")
    except ImportError as error:
        msg = "sentence-transformers extra is required for SentenceTransformerEmbedding"
        raise RuntimeError(msg) from error
