from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from yumeori.events import make_event
from yumeori.models import Event, JsonValue
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.recursion_layer import RecursionLayer, RecursionMode


@dataclass(frozen=True, slots=True)
class RecursionProbeStep:
    label: str
    maintenance_pressure: float
    recovery_need: float
    include_spontaneous_recall: bool


@dataclass(frozen=True, slots=True)
class RecursionProbeResult:
    log_dir: Path
    event_count: int
    quiet_count: int
    deepen_count: int
    thin_count: int


DEFAULT_RECURSION_PROBE_STEPS: tuple[RecursionProbeStep, ...] = (
    RecursionProbeStep(
        label="quiet",
        maintenance_pressure=0.2,
        recovery_need=0.1,
        include_spontaneous_recall=False,
    ),
    RecursionProbeStep(
        label="deepen",
        maintenance_pressure=0.2,
        recovery_need=0.1,
        include_spontaneous_recall=True,
    ),
    RecursionProbeStep(
        label="thin",
        maintenance_pressure=0.8,
        recovery_need=0.5,
        include_spontaneous_recall=False,
    ),
)


def run_recursion_probe(
    *,
    log_dir: Path | str,
    start: datetime,
    tick_seconds: float,
    steps: tuple[RecursionProbeStep, ...] = DEFAULT_RECURSION_PROBE_STEPS,
) -> RecursionProbeResult:
    path = Path(log_dir)
    logger = JsonlObservationLogger(path)
    layer = RecursionLayer()
    mode_counts: dict[RecursionMode, int] = {
        "quiet": 0,
        "deepen": 0,
        "thin": 0,
    }
    event_count = 0

    for tick_index, step in enumerate(steps, start=1):
        now = start + timedelta(seconds=tick_seconds * (tick_index - 1))
        events = [_tick_event(step, tick_index, now)]
        if step.include_spontaneous_recall:
            events.append(_spontaneous_recall_event(now))
        recursion_events = layer.process(events, now)
        for event in [*events, *recursion_events]:
            logger.append(event)
            event_count += 1
        for event in recursion_events:
            mode = _mode_from_payload(event.payload.get("mode"))
            if mode is not None:
                mode_counts[mode] += 1

    return RecursionProbeResult(
        log_dir=path,
        event_count=event_count,
        quiet_count=mode_counts["quiet"],
        deepen_count=mode_counts["deepen"],
        thin_count=mode_counts["thin"],
    )


def _tick_event(step: RecursionProbeStep, tick_count: int, timestamp: datetime) -> Event:
    return make_event(
        source="substrate",
        kind="tick",
        timestamp=timestamp,
        payload={
            "probe_step": step.label,
            "tick_count": tick_count,
            "maintenance_pressure": step.maintenance_pressure,
            "recovery_need": step.recovery_need,
            "valence_proxy": 0.0,
            "arousal_proxy": 0.4,
            "instability_index": 0.0,
        },
    )


def _spontaneous_recall_event(timestamp: datetime) -> Event:
    return make_event(
        source="memory",
        kind="spontaneous_recall",
        timestamp=timestamp,
        payload={
            "probe_step": "deepen",
            "retrieval_count": 1,
        },
    )


def _mode_from_payload(value: JsonValue) -> RecursionMode | None:
    if value == "quiet":
        return "quiet"
    if value == "deepen":
        return "deepen"
    if value == "thin":
        return "thin"
    return None
