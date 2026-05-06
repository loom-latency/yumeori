from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import MappingProxyType

from yumeori.models import Event
from yumeori.observation_logger import JsonlObservationLogger


@dataclass(frozen=True, slots=True)
class LogSummary:
    total_events: int
    tick_events: int
    spontaneous_recall_events: int
    memory_decay_events: int
    recursion_step_events: int
    structure_observation_events: int
    report_event_events: int
    report_error_events: int
    review_state_change_events: int
    kind_counts: Mapping[str, int]
    first_timestamp: datetime | None
    last_timestamp: datetime | None


def summarize_log(log_dir: Path | str) -> LogSummary:
    logger = JsonlObservationLogger(log_dir)
    return summarize_events(logger.read_all())


def summarize_events(events: Iterable[Event]) -> LogSummary:
    total_events = 0
    tick_events = 0
    spontaneous_recall_events = 0
    memory_decay_events = 0
    recursion_step_events = 0
    structure_observation_events = 0
    report_event_events = 0
    report_error_events = 0
    review_state_change_events = 0
    kind_counts: dict[str, int] = {}
    first_timestamp: datetime | None = None
    last_timestamp: datetime | None = None

    for event in events:
        total_events += 1
        kind_counts[event.kind] = kind_counts.get(event.kind, 0) + 1
        if event.kind == "tick":
            tick_events += 1
        elif event.kind == "spontaneous_recall":
            spontaneous_recall_events += 1
        elif event.kind == "memory_decay":
            memory_decay_events += 1
        elif event.kind == "recursion_step":
            recursion_step_events += 1
        elif event.kind == "structure_observation":
            structure_observation_events += 1
        elif event.kind == "report_event":
            report_event_events += 1
        elif event.kind == "report_error":
            report_error_events += 1
        elif event.kind == "review_state_change":
            review_state_change_events += 1

        if first_timestamp is None or event.timestamp < first_timestamp:
            first_timestamp = event.timestamp
        if last_timestamp is None or event.timestamp > last_timestamp:
            last_timestamp = event.timestamp

    return LogSummary(
        total_events=total_events,
        tick_events=tick_events,
        spontaneous_recall_events=spontaneous_recall_events,
        memory_decay_events=memory_decay_events,
        recursion_step_events=recursion_step_events,
        structure_observation_events=structure_observation_events,
        report_event_events=report_event_events,
        report_error_events=report_error_events,
        review_state_change_events=review_state_change_events,
        kind_counts=MappingProxyType(kind_counts),
        first_timestamp=first_timestamp,
        last_timestamp=last_timestamp,
    )
