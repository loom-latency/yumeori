from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from yumeori.events import make_event
from yumeori.observation_logger import JsonlObservationLogger


def test_appendしたら既存行を残して追記する() -> None:
    log_dir = Path("test-output") / f"logger-append-{uuid4().hex}"
    logger = JsonlObservationLogger(log_dir)
    first = make_event(source="substrate", kind="tick", timestamp=datetime(2026, 1, 1, tzinfo=UTC))
    second = make_event(
        source="memory",
        kind="memory_decay",
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
    )

    path = logger.append(first)
    logger.append(second)

    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2


def test_timestampの月でlogファイルを分ける() -> None:
    log_dir = Path("test-output") / f"logger-month-{uuid4().hex}"
    logger = JsonlObservationLogger(log_dir)
    january = make_event(
        source="substrate",
        kind="tick",
        timestamp=datetime(2026, 1, 31, tzinfo=UTC),
    )
    february = make_event(
        source="substrate",
        kind="tick",
        timestamp=datetime(2026, 2, 1, tzinfo=UTC),
    )

    january_path = logger.append(january)
    february_path = logger.append(february)

    assert january_path.name == "2026-01.jsonl"
    assert february_path.name == "2026-02.jsonl"


def test_read_allでjsonlをEventとして読める() -> None:
    log_dir = Path("test-output") / f"logger-read-{uuid4().hex}"
    logger = JsonlObservationLogger(log_dir)
    event = make_event(source="substrate", kind="tick", timestamp=datetime(2026, 1, 1, tzinfo=UTC))
    logger.append(event)

    loaded = list(logger.read_all())

    assert loaded[0].event_id == event.event_id
