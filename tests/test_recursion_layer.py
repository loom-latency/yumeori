from __future__ import annotations

from datetime import UTC, datetime

from yumeori.events import make_event
from yumeori.models import Event
from yumeori.recursion_layer import RecursionLayer


def _tick_event(pressure: float, recovery: float) -> Event:
    return make_event(
        source="substrate",
        kind="tick",
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        payload={
            "maintenance_pressure": pressure,
            "recovery_need": recovery,
            "valence_proxy": 0.0,
            "arousal_proxy": 0.4,
            "instability_index": 0.0,
        },
    )


def test_recursion_layerは回復要求が低いとquietになる() -> None:
    layer = RecursionLayer()

    events = layer.process(
        [_tick_event(pressure=0.2, recovery=0.1)], datetime(2026, 1, 1, tzinfo=UTC)
    )

    assert events[0].payload["mode"] == "quiet"
    assert events[0].payload["output_suppressed"] is True


def test_recursion_layerはpressureが高いとthinになる() -> None:
    layer = RecursionLayer()

    events = layer.process(
        [_tick_event(pressure=0.8, recovery=0.5)], datetime(2026, 1, 1, tzinfo=UTC)
    )

    assert events[0].payload["mode"] == "thin"
    assert events[0].payload["self_model_strength"] == 0.05


def test_recursion_layerは自発想起を受けるとdeepenになる() -> None:
    layer = RecursionLayer()
    recall = make_event(source="memory", kind="spontaneous_recall")

    events = layer.process(
        [_tick_event(pressure=0.2, recovery=0.1), recall],
        datetime(2026, 1, 1, tzinfo=UTC),
    )

    assert events[0].payload["mode"] == "deepen"
    assert events[0].payload["depth"] == 1
    assert events[0].payload["spontaneous_recall_input"] is True
