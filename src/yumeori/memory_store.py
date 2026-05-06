from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid4

from pydantic import Field

from yumeori.embeddings.toy import FloatVector
from yumeori.events import make_event
from yumeori.models import Event, MemoryEntry, StrictModel, SubstrateState

SECONDS_PER_DAY = 86_400.0


class EmbeddingProvider(Protocol):
    @property
    def dim(self) -> int: ...

    def embed(self, text: str) -> FloatVector: ...


class VectorIndex(Protocol):
    @property
    def count(self) -> int: ...

    def add(self, vector: FloatVector, entry_id: UUID) -> None: ...

    def remove(self, entry_id: UUID) -> None: ...

    def search(self, vector: FloatVector, k: int) -> list[tuple[UUID, float]]: ...


class MemoryStoreConfig(StrictModel):
    decay_tau_seconds: float = 30.0 * SECONDS_PER_DAY
    decay_floor: float = Field(default=0.05, ge=0.0, le=1.0)
    spontaneous_rate: float = Field(default=0.01, ge=0.0, le=1.0)
    state_similarity_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    random_weight: float = Field(default=0.2, ge=0.0, le=1.0)
    valence_weight: float = Field(default=0.2, ge=0.0, le=1.0)
    recency_weight: float = Field(default=0.2, ge=0.0, le=1.0)


@dataclass(frozen=True, slots=True)
class ScoredMemory:
    entry: MemoryEntry
    score: float


@dataclass(frozen=True, slots=True)
class MemoryIndexRebuild:
    entry_count: int
    index_count: int
    embedding_dimensions: int


@dataclass(frozen=True, slots=True)
class MemoryIndexRebuildProgress:
    entry_count: int
    index_count: int
    embedding_dimensions: int
    migrated_count: int
    done: bool


class MemoryStore:
    def __init__(
        self,
        embedding: EmbeddingProvider,
        index: VectorIndex,
        config: MemoryStoreConfig | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self._embedding = embedding
        self._index = index
        self._config = config or MemoryStoreConfig()
        self._rng = rng or random.Random()
        self._entries: dict[UUID, MemoryEntry] = {}

    @property
    def count(self) -> int:
        return len(self._entries)

    def write(
        self,
        content: str,
        state: SubstrateState,
        now: datetime,
        origin_event_id: UUID | None = None,
    ) -> MemoryEntry:
        entry = MemoryEntry(
            entry_id=uuid4(),
            encoded_at=now,
            content=content,
            valence_proxy_at_encode=state.valence_proxy,
            arousal_proxy_at_encode=state.arousal_proxy,
            retrieval_count=0,
            last_retrieved_at=None,
            origin_event_id=origin_event_id or uuid4(),
        )
        self._entries[entry.entry_id] = entry
        self._index.add(self._embedding.embed(content), entry.entry_id)
        return entry

    def decay(self, now: datetime) -> list[Event]:
        events: list[Event] = []
        for entry_id, entry in list(self._entries.items()):
            elapsed_seconds = max(0.0, (now - entry.encoded_at).total_seconds())
            decayed = math.exp(-elapsed_seconds / self._config.decay_tau_seconds)
            weight = min(1.0, max(self._config.decay_floor, decayed))
            updated = entry.model_copy(update={"decay_weight": weight})
            self._entries[entry_id] = updated
            events.append(
                make_event(
                    source="memory",
                    kind="memory_decay",
                    timestamp=now,
                    payload={
                        "entry_id": str(entry_id),
                        "decay_weight": weight,
                    },
                )
            )
        return events

    def retrieve(self, query: str, k: int) -> list[MemoryEntry]:
        query_vector = self._embedding.embed(query)
        results = self._index.search(query_vector, k)
        return [
            self._entries[entry_id] for entry_id, _score in results if entry_id in self._entries
        ]

    def rebuild_index(
        self,
        embedding: EmbeddingProvider,
        index: VectorIndex,
    ) -> MemoryIndexRebuild:
        for entry in self._entries.values():
            index.add(embedding.embed(entry.content), entry.entry_id)
        self._embedding = embedding
        self._index = index
        return MemoryIndexRebuild(
            entry_count=len(self._entries),
            index_count=index.count,
            embedding_dimensions=embedding.dim,
        )

    def start_index_rebuild(
        self,
        embedding: EmbeddingProvider,
        index: VectorIndex,
    ) -> MemoryIndexRebuildSession:
        return MemoryIndexRebuildSession(
            store=self,
            embedding=embedding,
            index=index,
            entries=list(self._entries.values()),
        )

    def apply_rebuilt_index(self, embedding: EmbeddingProvider, index: VectorIndex) -> None:
        self._embedding = embedding
        self._index = index

    def spontaneous_retrieve(self, state: SubstrateState, now: datetime) -> MemoryEntry | None:
        if not self._entries or self._rng.random() > self._config.spontaneous_rate:
            return None

        state_vector = self._embedding.embed(self._state_signature(state))
        similarities = dict(self._index.search(state_vector, self._index.count))
        scored = [
            self._score_entry(entry, similarities.get(entry.entry_id, 0.0), state, now)
            for entry in self._entries.values()
        ]
        selected = self._weighted_sample(scored)
        if selected is None:
            return None

        updated = selected.model_copy(
            update={
                "retrieval_count": selected.retrieval_count + 1,
                "last_retrieved_at": now,
            }
        )
        self._entries[updated.entry_id] = updated
        return updated

    def make_spontaneous_recall_event(self, entry: MemoryEntry, now: datetime) -> Event:
        return make_event(
            source="memory",
            kind="spontaneous_recall",
            timestamp=now,
            payload={
                "entry_id": str(entry.entry_id),
                "retrieval_count": entry.retrieval_count,
            },
        )

    def _score_entry(
        self,
        entry: MemoryEntry,
        similarity: float,
        state: SubstrateState,
        now: datetime,
    ) -> ScoredMemory:
        elapsed_days = max(0.0, (now - entry.encoded_at).total_seconds() / SECONDS_PER_DAY)
        recency_bonus = 1.0 / (1.0 + elapsed_days)
        valence_match = 1.0 - min(
            1.0,
            abs(entry.valence_proxy_at_encode - state.valence_proxy) / 2.0,
        )
        score = entry.decay_weight * (
            self._config.state_similarity_weight * max(0.0, similarity)
            + self._config.random_weight * self._rng.random()
            + self._config.valence_weight * valence_match
            + self._config.recency_weight * recency_bonus
        )
        return ScoredMemory(entry=entry, score=score)

    def _weighted_sample(self, scored: list[ScoredMemory]) -> MemoryEntry | None:
        total = sum(max(0.0, item.score) for item in scored)
        if total <= 0.0:
            return None
        target = self._rng.random() * total
        cursor = 0.0
        for item in scored:
            cursor += max(0.0, item.score)
            if cursor >= target:
                return item.entry
        return scored[-1].entry

    def _state_signature(self, state: SubstrateState) -> str:
        pressure = "pressure_high" if state.maintenance_pressure >= 0.5 else "pressure_low"
        recovery = "recovery_high" if state.recovery_need >= 0.5 else "recovery_low"
        valence = "valence_positive" if state.valence_proxy >= 0.0 else "valence_negative"
        arousal = "arousal_high" if state.arousal_proxy >= 0.5 else "arousal_low"
        return f"{pressure} {recovery} {valence} {arousal}"


class MemoryIndexRebuildSession:
    def __init__(
        self,
        store: MemoryStore,
        embedding: EmbeddingProvider,
        index: VectorIndex,
        entries: list[MemoryEntry],
    ) -> None:
        self._store = store
        self._embedding = embedding
        self._index = index
        self._entries = entries
        self._cursor = 0

    def step(self, batch_size: int) -> MemoryIndexRebuildProgress:
        if batch_size <= 0:
            msg = "batch_size must be positive"
            raise ValueError(msg)

        upper = min(len(self._entries), self._cursor + batch_size)
        for entry in self._entries[self._cursor : upper]:
            self._index.add(self._embedding.embed(entry.content), entry.entry_id)
        self._cursor = upper

        done = self._cursor >= len(self._entries)
        if done:
            self._store.apply_rebuilt_index(self._embedding, self._index)

        return MemoryIndexRebuildProgress(
            entry_count=len(self._entries),
            index_count=self._index.count,
            embedding_dimensions=self._embedding.dim,
            migrated_count=self._cursor,
            done=done,
        )
