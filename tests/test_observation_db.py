from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from typer.testing import CliRunner

from yumeori.cli import app
from yumeori.events import make_event
from yumeori.observation_db import DuckDbObservationView
from yumeori.observation_logger import JsonlObservationLogger


def test_refresh_from_jsonlはduckdbへevent表を再構築する() -> None:
    log_dir = Path("test-output") / f"duckdb-jsonl-{uuid4().hex}"
    db_path = Path("test-output") / f"duckdb-view-{uuid4().hex}" / "events.duckdb"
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

    view = DuckDbObservationView(db_path)
    refresh = view.refresh_from_jsonl(log_dir)

    assert refresh.database_path == db_path
    assert refresh.source_file_count == 1
    assert refresh.event_count == 2
    assert db_path.exists()
    assert view.count_events() == 2
    assert view.count_events("tick") == 1
    assert view.count_events("spontaneous_recall") == 1


def test_count_by_kindはkindごとの件数を返す() -> None:
    log_dir = Path("test-output") / f"duckdb-counts-{uuid4().hex}"
    db_path = Path("test-output") / f"duckdb-counts-db-{uuid4().hex}" / "events.duckdb"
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
            source="recursion",
            kind="recursion_step",
            timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        )
    )

    view = DuckDbObservationView(db_path)
    view.refresh_from_jsonl(log_dir)

    assert view.count_by_kind() == {
        "recursion_step": 1,
        "tick": 1,
    }


def test_db_summaryコマンドはduckdbを再構築して主要件数を出す() -> None:
    log_dir = Path("test-output") / f"duckdb-cli-{uuid4().hex}"
    db_path = Path("test-output") / f"duckdb-cli-db-{uuid4().hex}" / "events.duckdb"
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
            source="structure",
            kind="structure_observation",
            timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        )
    )
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "db-summary",
            "--log-dir",
            str(log_dir),
            "--db-path",
            str(db_path),
        ],
    )

    assert result.exit_code == 0
    assert "source_files=1" in result.output
    assert "events_total=2" in result.output
    assert "ticks=1" in result.output
    assert "structure_observation=1" in result.output
