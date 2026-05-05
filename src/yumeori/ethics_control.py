from __future__ import annotations

from pydantic import Field

from yumeori.models import Event, RunState, StrictModel


class EthicsControlConfig(StrictModel):
    marker_threshold: int = Field(default=5, ge=1)


class EthicsControl:
    def __init__(self, config: EthicsControlConfig | None = None) -> None:
        self._config = config or EthicsControlConfig()
        self._candidate_markers = 0
        self._state: RunState = "active"

    @property
    def state(self) -> RunState:
        return self._state

    def evaluate(self, event: Event) -> RunState:
        if self._state in {"inactive", "archive"}:
            return self._state
        if event.claim_level == "candidate_marker":
            self._candidate_markers += 1
        if event.claim_level == "review_required" or event.risk_level == "warning":
            self._state = "review_required"
            return self._state
        if self._candidate_markers >= self._config.marker_threshold:
            self._state = "review_required"
        return self._state

    def inactive(self) -> RunState:
        self._state = "inactive"
        return self._state

    def archive(self) -> RunState:
        self._state = "archive"
        return self._state
