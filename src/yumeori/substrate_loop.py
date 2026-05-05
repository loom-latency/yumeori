from __future__ import annotations

from datetime import datetime

from yumeori.events import make_event
from yumeori.memory_store import MemoryStore
from yumeori.models import Event, SubstrateState


class SimpleSubstrateLoop:
    def __init__(self, memory_store: MemoryStore) -> None:
        self._memory_store = memory_store
        self._tick_count = 0

    def tick(self, now: datetime) -> list[Event]:
        self._tick_count += 1
        state = self._state()
        events = [
            make_event(
                source="substrate",
                kind="tick",
                timestamp=now,
                payload={
                    "tick_count": self._tick_count,
                    "maintenance_pressure": state.maintenance_pressure,
                    "recovery_need": state.recovery_need,
                    "valence_proxy": state.valence_proxy,
                    "arousal_proxy": state.arousal_proxy,
                    "instability_index": state.instability_index,
                },
            )
        ]
        events.extend(self._memory_store.decay(now))
        recalled = self._memory_store.spontaneous_retrieve(state, now)
        if recalled is not None:
            events.append(self._memory_store.make_spontaneous_recall_event(recalled, now))
        return events

    def _state(self) -> SubstrateState:
        pressure = min(1.0, self._memory_store.count / 10_000.0)
        recovery = min(1.0, pressure * 0.5)
        arousal = 0.2 + min(0.6, self._tick_count / 1_000.0)
        instability = min(1.0, pressure + (0.1 if self._tick_count % 97 == 0 else 0.0))
        return SubstrateState(
            maintenance_pressure=pressure,
            recovery_need=recovery,
            valence_proxy=0.0,
            arousal_proxy=arousal,
            instability_index=instability,
        )
