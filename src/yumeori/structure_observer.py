from __future__ import annotations

from datetime import datetime

from pydantic import Field

from yumeori.events import make_event
from yumeori.models import Event, StrictModel


class StructureObserverConfig(StrictModel):
    subsample_rate: int = Field(default=100, ge=1)


class StructureObserver:
    def __init__(self, config: StructureObserverConfig | None = None) -> None:
        self._config = config or StructureObserverConfig()
        self._tick_count = 0

    def observe(self, events: list[Event], now: datetime) -> list[Event]:
        tick_event = _latest_event(events, "substrate", "tick")
        if tick_event is None:
            return []

        self._tick_count += 1
        if self._tick_count % self._config.subsample_rate != 0:
            return []

        spontaneous_recall_count = _count_events(events, "memory", "spontaneous_recall")
        memory_event_count = _count_source(events, "memory")
        recursion_event_count = _count_source(events, "recursion")
        instability = _payload_float(tick_event, "instability_index")
        arousal = _payload_float(tick_event, "arousal_proxy")

        return [
            make_event(
                source="structure",
                kind="structure_observation",
                timestamp=now,
                payload={
                    "tick_count": self._tick_count,
                    "state_geometry_status": "observed",
                    "state_geometry_variation": min(1.0, instability + arousal),
                    "iit_proxy_status": "observed" if memory_event_count > 0 else "not_observed",
                    "iit_dependency_events": memory_event_count,
                    "criticality_proxy_status": "observed",
                    "criticality_cascade_size": len(events),
                    "coupling_gate_status": (
                        "observed" if spontaneous_recall_count > 0 else "not_observed"
                    ),
                    "recursion_events": recursion_event_count,
                },
            )
        ]


def _latest_event(events: list[Event], source: str, kind: str) -> Event | None:
    for event in reversed(events):
        if event.source == source and event.kind == kind:
            return event
    return None


def _count_events(events: list[Event], source: str, kind: str) -> int:
    return sum(1 for event in events if event.source == source and event.kind == kind)


def _count_source(events: list[Event], source: str) -> int:
    return sum(1 for event in events if event.source == source)


def _payload_float(event: Event, key: str) -> float:
    value = event.payload.get(key)
    if isinstance(value, int | float):
        return float(value)
    return 0.0
