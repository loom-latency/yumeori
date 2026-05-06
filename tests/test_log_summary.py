from __future__ import annotations

from datetime import UTC, datetime

from yumeori.events import make_event
from yumeori.log_summary import summarize_events


def test_summarize_eventsは主要event数を数える() -> None:
    first = make_event(
        source="substrate",
        kind="tick",
        timestamp=datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC),
    )
    second = make_event(
        source="memory",
        kind="memory_decay",
        timestamp=datetime(2026, 1, 1, 0, 0, 10, tzinfo=UTC),
    )
    third = make_event(
        source="memory",
        kind="spontaneous_recall",
        timestamp=datetime(2026, 1, 1, 0, 0, 20, tzinfo=UTC),
    )
    fourth = make_event(
        source="recursion",
        kind="recursion_step",
        timestamp=datetime(2026, 1, 1, 0, 0, 30, tzinfo=UTC),
    )
    fifth = make_event(
        source="structure",
        kind="structure_observation",
        timestamp=datetime(2026, 1, 1, 0, 0, 40, tzinfo=UTC),
    )
    sixth = make_event(
        source="report",
        kind="report_event",
        timestamp=datetime(2026, 1, 1, 0, 0, 50, tzinfo=UTC),
    )
    seventh = make_event(
        source="report",
        kind="report_error",
        timestamp=datetime(2026, 1, 1, 0, 1, 0, tzinfo=UTC),
    )

    summary = summarize_events([first, second, third, fourth, fifth, sixth, seventh])

    assert summary.total_events == 7
    assert summary.tick_events == 1
    assert summary.memory_decay_events == 1
    assert summary.spontaneous_recall_events == 1
    assert summary.recursion_step_events == 1
    assert summary.structure_observation_events == 1
    assert summary.report_event_events == 1
    assert summary.report_error_events == 1
    assert summary.first_timestamp == datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC)
    assert summary.last_timestamp == datetime(2026, 1, 1, 0, 1, 0, tzinfo=UTC)
