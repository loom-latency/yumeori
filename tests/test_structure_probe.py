from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from typer.testing import CliRunner

from yumeori.cli import app
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.structure_probe import run_structure_probe


def test_run_structure_probeは4軸観察logを残す() -> None:
    log_dir = Path("test-output") / f"structure-probe-{uuid4().hex}"

    result = run_structure_probe(
        log_dir=log_dir,
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
    )
    events = list(JsonlObservationLogger(log_dir).read_all())
    structure_events = [event for event in events if event.kind == "structure_observation"]

    assert result.event_count == 5
    assert result.state_geometry_status == "observed"
    assert result.iit_proxy_status == "observed"
    assert result.criticality_proxy_status == "observed"
    assert result.coupling_gate_status == "observed"
    assert result.recursion_events == 1
    assert len(structure_events) == 1


def test_structure_probeコマンドは4軸状態を表示する() -> None:
    log_dir = Path("test-output") / f"structure-probe-cli-{uuid4().hex}"
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "structure-probe",
            "--log-dir",
            str(log_dir),
            "--timestamp",
            "2026-01-01T00:00:00Z",
        ],
    )

    assert result.exit_code == 0
    assert "events_total=5" in result.stdout
    assert "state_geometry_status=observed" in result.stdout
    assert "iit_proxy_status=observed" in result.stdout
    assert "criticality_proxy_status=observed" in result.stdout
    assert "coupling_gate_status=observed" in result.stdout
    assert "recursion_events=1" in result.stdout
