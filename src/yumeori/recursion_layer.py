from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import Field

from yumeori.events import make_event
from yumeori.models import Event, StrictModel

RecursionMode = Literal["deepen", "thin", "quiet"]


class RecursionLayerConfig(StrictModel):
    max_depth: int = Field(default=2, ge=0, le=3)
    thin_pressure_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    quiet_recovery_threshold: float = Field(default=0.2, ge=0.0, le=1.0)


@dataclass(slots=True)
class RecursionState:
    mode: RecursionMode = "quiet"
    depth: int = 0
    prior_strength: float = 0.2
    self_model_strength: float = 0.2
    prediction_horizon: float = 0.0


class RecursionLayer:
    def __init__(self, config: RecursionLayerConfig | None = None) -> None:
        self._config = config or RecursionLayerConfig()
        self._state = RecursionState()

    @property
    def state(self) -> RecursionState:
        return self._state

    def process(self, events: list[Event], now: datetime) -> list[Event]:
        tick_event = _latest_event(events, "substrate", "tick")
        if tick_event is None:
            return []

        maintenance_pressure = _payload_float(tick_event, "maintenance_pressure")
        recovery_need = _payload_float(tick_event, "recovery_need")
        recalled = _has_event(events, "memory", "spontaneous_recall")
        self._state = self._next_state(maintenance_pressure, recovery_need, recalled)

        return [
            make_event(
                source="recursion",
                kind="recursion_step",
                timestamp=now,
                payload={
                    "mode": self._state.mode,
                    "depth": self._state.depth,
                    "prior_strength": self._state.prior_strength,
                    "self_model_strength": self._state.self_model_strength,
                    "prediction_horizon": self._state.prediction_horizon,
                    "output_suppressed": self._state.mode == "quiet",
                    "spontaneous_recall_input": recalled,
                },
            )
        ]

    def _next_state(
        self,
        maintenance_pressure: float,
        recovery_need: float,
        recalled: bool,
    ) -> RecursionState:
        if recalled:
            depth = min(self._config.max_depth, max(1, self._state.depth + 1))
            return RecursionState(
                mode="deepen",
                depth=depth,
                prior_strength=0.7,
                self_model_strength=0.7,
                prediction_horizon=float(depth),
            )

        if maintenance_pressure > self._config.thin_pressure_threshold:
            depth = max(0, self._state.depth - 1)
            return RecursionState(
                mode="thin",
                depth=depth,
                prior_strength=0.05,
                self_model_strength=0.05,
                prediction_horizon=0.0,
            )

        if recovery_need < self._config.quiet_recovery_threshold:
            return RecursionState(mode="quiet")

        depth = min(self._config.max_depth, max(1, self._state.depth))
        return RecursionState(
            mode="deepen",
            depth=depth,
            prior_strength=0.5,
            self_model_strength=0.5,
            prediction_horizon=float(depth),
        )


def _latest_event(events: list[Event], source: str, kind: str) -> Event | None:
    for event in reversed(events):
        if event.source == source and event.kind == kind:
            return event
    return None


def _has_event(events: list[Event], source: str, kind: str) -> bool:
    return any(event.source == source and event.kind == kind for event in events)


def _payload_float(event: Event, key: str) -> float:
    value = event.payload.get(key)
    if isinstance(value, int | float):
        return float(value)
    return 0.0
