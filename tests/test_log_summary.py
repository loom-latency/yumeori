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

    summary = summarize_events([first, second, third])

    assert summary.total_events == 3
    assert summary.tick_events == 1
    assert summary.memory_decay_events == 1
    assert summary.spontaneous_recall_events == 1
    assert summary.first_timestamp == datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC)
    assert summary.last_timestamp == datetime(2026, 1, 1, 0, 0, 20, tzinfo=UTC)
