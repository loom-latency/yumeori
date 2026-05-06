from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from typer.testing import CliRunner

from yumeori.cli import app
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.recursion_probe import run_recursion_probe


def test_run_recursion_probeは3modeをlogに残す() -> None:
    log_dir = Path("test-output") / f"recursion-probe-{uuid4().hex}"

    result = run_recursion_probe(
        log_dir=log_dir,
        start=datetime(2026, 1, 1, tzinfo=UTC),
        tick_seconds=10.0,
    )
    events = list(JsonlObservationLogger(log_dir).read_all())
    modes = [event.payload.get("mode") for event in events if event.kind == "recursion_step"]

    assert result.event_count == 7
    assert result.quiet_count == 1
    assert result.deepen_count == 1
    assert result.thin_count == 1
    assert modes == ["quiet", "deepen", "thin"]


def test_recursion_probeコマンドは3mode件数を表示する() -> None:
    log_dir = Path("test-output") / f"recursion-probe-cli-{uuid4().hex}"
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "recursion-probe",
            "--log-dir",
            str(log_dir),
            "--timestamp",
            "2026-01-01T00:00:00Z",
        ],
    )

    assert result.exit_code == 0
    assert "events_total=7" in result.stdout
    assert "quiet=1" in result.stdout
    assert "deepen=1" in result.stdout
    assert "thin=1" in result.stdout
