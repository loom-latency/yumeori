from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from yumeori.embeddings import ToyEmbedding
from yumeori.indexes import NumpyLinearSearch
from yumeori.memory_store import MemoryStore, MemoryStoreConfig
from yumeori.models import SubstrateState


def _state() -> SubstrateState:
    return SubstrateState(
        maintenance_pressure=0.2,
        recovery_need=0.1,
        valence_proxy=0.3,
        arousal_proxy=0.4,
        instability_index=0.0,
    )


def test_empty_storeをdecayしてもeventは出ない() -> None:
    embedding = ToyEmbedding()
    store = MemoryStore(embedding, NumpyLinearSearch(embedding.dim))

    events = store.decay(datetime(2026, 1, 1, tzinfo=UTC))

    assert events == []


def test_spontaneous_retrieveはseed固定で再現できる() -> None:
    embedding = ToyEmbedding()
    store = MemoryStore(
        embedding,
        NumpyLinearSearch(embedding.dim),
        config=MemoryStoreConfig(spontaneous_rate=1.0),
        rng=random.Random(7),
    )
    now = datetime(2026, 1, 1, tzinfo=UTC)
    entry = store.write("pressure low recovery low valence positive", _state(), now)

    recalled = store.spontaneous_retrieve(_state(), now + timedelta(seconds=10))

    assert recalled is not None
    assert recalled.entry_id == entry.entry_id
    assert recalled.retrieval_count == 1


def test_retrieveは類似するmemoryを返す() -> None:
    embedding = ToyEmbedding()
    store = MemoryStore(embedding, NumpyLinearSearch(embedding.dim))
    now = datetime(2026, 1, 1, tzinfo=UTC)
    entry = store.write("quiet maintenance pressure", _state(), now)

    results = store.retrieve("maintenance pressure", 1)

    assert results[0].entry_id == entry.entry_id


def test_rebuild_indexは既存memoryを新しいindexへ再投入する() -> None:
    embedding = ToyEmbedding()
    store = MemoryStore(embedding, NumpyLinearSearch(embedding.dim))
    now = datetime(2026, 1, 1, tzinfo=UTC)
    entry = store.write("quiet maintenance pressure", _state(), now)
    new_embedding = ToyEmbedding()
    new_index = NumpyLinearSearch(new_embedding.dim)

    rebuild = store.rebuild_index(new_embedding, new_index)
    results = store.retrieve("maintenance pressure", 1)

    assert rebuild.entry_count == 1
    assert rebuild.index_count == 1
    assert rebuild.embedding_dimensions == new_embedding.dim
    assert results[0].entry_id == entry.entry_id
