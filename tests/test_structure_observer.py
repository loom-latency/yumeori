from __future__ import annotations

from datetime import UTC, datetime

from yumeori.events import make_event
from yumeori.models import Event
from yumeori.structure_observer import StructureObserver, StructureObserverConfig


def _tick_event(instability: float = 0.1) -> Event:
    return make_event(
        source="substrate",
        kind="tick",
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        payload={
            "maintenance_pressure": 0.2,
            "recovery_need": 0.3,
            "valence_proxy": 0.0,
            "arousal_proxy": 0.4,
            "instability_index": instability,
        },
    )


def test_structure_observerは指定間隔で4軸eventを出す() -> None:
    observer = StructureObserver(StructureObserverConfig(subsample_rate=2))
    now = datetime(2026, 1, 1, tzinfo=UTC)

    first = observer.observe([_tick_event()], now)
    second = observer.observe(
        [_tick_event(), make_event(source="memory", kind="memory_decay")], now
    )

    assert first == []
    assert len(second) == 1
    assert second[0].source == "structure"
    assert second[0].kind == "structure_observation"
    assert second[0].payload["state_geometry_status"] == "observed"
    assert second[0].payload["iit_proxy_status"] == "observed"
    assert second[0].payload["criticality_proxy_status"] == "observed"
    assert second[0].payload["coupling_gate_status"] == "not_observed"
