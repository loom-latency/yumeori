from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from typer.testing import CliRunner

from yumeori.cli import app
from yumeori.events import make_event
from yumeori.log_summary import summarize_events
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.run_validation import validate_summary


def test_validate_summaryはtick数と自発想起を満たすとokになる() -> None:
    summary = summarize_events(
        [
            make_event(
                source="substrate",
                kind="tick",
                timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            ),
            make_event(
                source="memory",
                kind="spontaneous_recall",
                timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            ),
        ]
    )

    result = validate_summary(summary=summary, expected_ticks=1)

    assert result.ok is True
    assert result.ticks_ok is True
    assert result.spontaneous_recall_ok is True


def test_validate_summaryは自発想起が無いとngになる() -> None:
    summary = summarize_events(
        [
            make_event(
                source="substrate",
                kind="tick",
                timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            )
        ]
    )

    result = validate_summary(summary=summary, expected_ticks=1)

    assert result.ok is False
    assert result.ticks_ok is True
    assert result.spontaneous_recall_ok is False


def test_validate_runコマンドは条件を満たすlogで成功する() -> None:
    log_dir = Path("test-output") / f"validate-run-ok-{uuid4().hex}"
    logger = JsonlObservationLogger(log_dir)
    logger.append(
        make_event(
            source="substrate",
            kind="tick",
            timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        )
    )
    logger.append(
        make_event(
            source="memory",
            kind="spontaneous_recall",
            timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        )
    )
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-run",
            "--log-dir",
            str(log_dir),
            "--expected-ticks",
            "1",
        ],
    )

    assert result.exit_code == 0
    assert "ok=true" in result.stdout
    assert "ticks_ok=true" in result.stdout
    assert "spontaneous_recall_ok=true" in result.stdout


def test_validate_runコマンドは条件未達で失敗する() -> None:
    log_dir = Path("test-output") / f"validate-run-ng-{uuid4().hex}"
    logger = JsonlObservationLogger(log_dir)
    logger.append(
        make_event(
            source="substrate",
            kind="tick",
            timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        )
    )
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-run",
            "--log-dir",
            str(log_dir),
            "--expected-ticks",
            "2",
        ],
    )

    assert result.exit_code == 1
    assert "ok=false" in result.stdout
    assert "ticks_ok=false" in result.stdout
    assert "spontaneous_recall_ok=false" in result.stdout
