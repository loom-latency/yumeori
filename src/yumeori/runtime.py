from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from yumeori.ethics_control import EthicsControl
from yumeori.events import make_event
from yumeori.models import Event, RunState
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.report_layer import ReportLayer
from yumeori.substrate_loop import SimpleSubstrateLoop


@dataclass(slots=True)
class RuntimeResult:
    events: list[Event]
    review_state: RunState


class EventObserver(Protocol):
    def observe(self, events: list[Event], now: datetime) -> list[Event]: ...


class EventProcessor(Protocol):
    def process(self, events: list[Event], now: datetime) -> list[Event]: ...


class YumeoriRuntime:
    def __init__(
        self,
        substrate_loop: SimpleSubstrateLoop,
        logger: JsonlObservationLogger,
        ethics_control: EthicsControl,
        recursion_layer: EventProcessor | None = None,
        structure_observer: EventObserver | None = None,
        report_layer: ReportLayer | None = None,
        report_interval_ticks: int = 1000,
    ) -> None:
        if report_interval_ticks <= 0:
            msg = "report_interval_ticks must be positive"
            raise ValueError(msg)
        self._substrate_loop = substrate_loop
        self._logger = logger
        self._ethics_control = ethics_control
        self._recursion_layer = recursion_layer
        self._structure_observer = structure_observer
        self._report_layer = report_layer
        self._report_interval_ticks = report_interval_ticks
        self._tick_index = 0

    def run_once(self, now: datetime) -> RuntimeResult:
        start_state = self._ethics_control.state
        if start_state in {"inactive", "archive"}:
            return RuntimeResult(events=[], review_state=start_state)

        events = self._substrate_loop.tick(now)
        if start_state == "active" and self._recursion_layer is not None:
            events.extend(self._recursion_layer.process(events, now))
        if self._structure_observer is not None:
            events.extend(self._structure_observer.observe(events, now))
        if (
            start_state == "active"
            and self._report_layer is not None
            and self._tick_index % self._report_interval_ticks == 0
        ):
            try:
                report_event = self._report_layer.report(_build_report_state(events, now))
            except Exception as exc:
                events.append(_build_report_error_event(type(exc).__name__, now))
            else:
                if report_event is not None:
                    events.append(report_event)
        self._tick_index += 1

        appended: list[Event] = []
        for event in events:
            self._logger.append(event)
            appended.append(event)
            previous = self._ethics_control.state
            current = self._ethics_control.evaluate(event)
            if current != previous:
                state_event = make_event(
                    source="ethics",
                    kind="review_state_change",
                    timestamp=now,
                    payload={"from_state": previous, "to_state": current},
                )
                self._logger.append(state_event)
                appended.append(state_event)
        return RuntimeResult(events=appended, review_state=self._ethics_control.state)

    def run_ticks(self, start: datetime, tick_count: int, tick_seconds: float) -> RuntimeResult:
        events: list[Event] = []
        for tick_index in range(tick_count):
            now = start + timedelta(seconds=tick_seconds * tick_index)
            result = self.run_once(now)
            events.extend(result.events)
        return RuntimeResult(events=events, review_state=self._ethics_control.state)


def _build_report_state(events: list[Event], now: datetime) -> str:
    kinds = ", ".join(event.kind for event in events)
    return f"timestamp={now.isoformat()}; event_count={len(events)}; event_kinds={kinds}"


def _build_report_error_event(error_type: str, now: datetime) -> Event:
    return make_event(
        source="report",
        kind="report_error",
        timestamp=now,
        risk_level="warning",
        payload={"error_type": error_type},
    )
