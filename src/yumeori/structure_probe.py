from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from yumeori.events import make_event
from yumeori.models import Event, JsonValue
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.structure_observer import StructureObserver, StructureObserverConfig


@dataclass(frozen=True, slots=True)
class StructureProbeResult:
    log_dir: Path
    event_count: int
    state_geometry_status: str
    iit_proxy_status: str
    criticality_proxy_status: str
    coupling_gate_status: str
    recursion_events: int


def run_structure_probe(*, log_dir: Path | str, timestamp: datetime) -> StructureProbeResult:
    path = Path(log_dir)
    logger = JsonlObservationLogger(path)
    observer = StructureObserver(StructureObserverConfig(subsample_rate=1))
    input_events = _input_events(timestamp)
    structure_events = observer.observe(input_events, timestamp)
    all_events = [*input_events, *structure_events]
    for event in all_events:
        logger.append(event)

    if len(structure_events) != 1:
        msg = "structure probe expected exactly one structure_observation event"
        raise RuntimeError(msg)

    payload = structure_events[0].payload
    return StructureProbeResult(
        log_dir=path,
        event_count=len(all_events),
        state_geometry_status=_string_payload(payload.get("state_geometry_status")),
        iit_proxy_status=_string_payload(payload.get("iit_proxy_status")),
        criticality_proxy_status=_string_payload(payload.get("criticality_proxy_status")),
        coupling_gate_status=_string_payload(payload.get("coupling_gate_status")),
        recursion_events=_int_payload(payload.get("recursion_events")),
    )


def _input_events(timestamp: datetime) -> list[Event]:
    return [
        make_event(
            source="substrate",
            kind="tick",
            timestamp=timestamp,
            payload={
                "tick_count": 1,
                "maintenance_pressure": 0.2,
                "recovery_need": 0.3,
                "valence_proxy": 0.0,
                "arousal_proxy": 0.4,
                "instability_index": 0.2,
            },
        ),
        make_event(
            source="memory",
            kind="memory_decay",
            timestamp=timestamp,
            payload={"decay_weight": 1.0},
        ),
        make_event(
            source="memory",
            kind="spontaneous_recall",
            timestamp=timestamp,
            payload={"retrieval_count": 1},
        ),
        make_event(
            source="recursion",
            kind="recursion_step",
            timestamp=timestamp,
            payload={"mode": "deepen", "depth": 1},
        ),
    ]


def _string_payload(value: JsonValue) -> str:
    if isinstance(value, str):
        return value
    msg = "string payload value was expected"
    raise TypeError(msg)


def _int_payload(value: JsonValue) -> int:
    if isinstance(value, int):
        return value
    msg = "integer payload value was expected"
    raise TypeError(msg)
