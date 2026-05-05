from __future__ import annotations

from datetime import UTC, datetime

from yumeori.ethics_control import EthicsControl, EthicsControlConfig
from yumeori.events import make_event


def test_candidate_markerが閾値に達したらreview_requiredになる() -> None:
    ethics = EthicsControl(EthicsControlConfig(marker_threshold=2))
    first = make_event(
        source="ethics",
        kind="marker",
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        claim_level="candidate_marker",
    )
    second = make_event(
        source="ethics",
        kind="marker",
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        claim_level="candidate_marker",
    )

    assert ethics.evaluate(first) == "active"
    assert ethics.evaluate(second) == "review_required"


def test_warning_eventなら即review_requiredになる() -> None:
    ethics = EthicsControl()
    event = make_event(
        source="ethics",
        kind="boundary_violation",
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        risk_level="warning",
    )

    assert ethics.evaluate(event) == "review_required"
