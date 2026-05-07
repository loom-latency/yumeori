from __future__ import annotations

import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from uuid import uuid4

import pytest
from typer.testing import CliRunner

import yumeori.cli as cli
from yumeori.cli import app
from yumeori.events import make_event
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.ollama_preflight import OllamaPreflightResult


def test_run_onceはtick_eventをlogに書く() -> None:
    log_dir = Path("test-output") / f"cli-run-once-{uuid4().hex}"
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "run-once",
            "--log-dir",
            str(log_dir),
            "--timestamp",
            "2026-01-01T00:00:00Z",
        ],
    )

    assert result.exit_code == 0
    assert "1 events logged" in result.stdout
    assert (log_dir / "2026-01.jsonl").exists()


def test_runは指定tick数をlogに書く() -> None:
    log_dir = Path("test-output") / f"cli-run-{uuid4().hex}"
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "run",
            "--log-dir",
            str(log_dir),
            "--ticks",
            "3",
            "--tick-seconds",
            "10",
            "--timestamp",
            "2026-01-01T00:00:00Z",
        ],
    )

    assert result.exit_code == 0
    assert "3 ticks completed" in result.stdout
    assert "3 events logged" in result.stdout


def test_run_real_timeは累計event数を表示する() -> None:
    log_dir = Path("test-output") / f"cli-real-time-{uuid4().hex}"
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "run",
            "--log-dir",
            str(log_dir),
            "--ticks",
            "3",
            "--tick-seconds",
            "0.001",
            "--real-time",
        ],
    )

    assert result.exit_code == 0
    assert "3 ticks completed" in result.stdout
    assert "3 events logged" in result.stdout


def test_run_real_timeは単調時計の経過をtimestampに使う(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monotonic_now = 100.0
    sleep_calls: list[float] = []

    def fake_monotonic() -> float:
        return monotonic_now

    def fake_sleep(seconds: float) -> None:
        nonlocal monotonic_now
        sleep_calls.append(seconds)
        monotonic_now += seconds

    class RecordingRuntime:
        def __init__(self) -> None:
            self.timestamps: list[datetime] = []

        def run_once(self, now: datetime) -> cli.RuntimeResult:
            self.timestamps.append(now)
            return cli.RuntimeResult(events=[], review_state="active")

    monkeypatch.setattr(cli.time, "monotonic", fake_monotonic)
    monkeypatch.setattr(cli.time, "sleep", fake_sleep)
    runtime = RecordingRuntime()
    runner = CliRunner()

    def fake_build_runtime(_config: cli.RuntimeFactoryConfig) -> cli.YumeoriRuntime:
        return cast(cli.YumeoriRuntime, runtime)

    monkeypatch.setattr(cli, "build_runtime", fake_build_runtime)
    result = runner.invoke(
        app,
        [
            "run",
            "--ticks",
            "3",
            "--tick-seconds",
            "5",
            "--real-time",
        ],
    )

    assert result.exit_code == 0
    assert "review_state=active" in result.stdout
    assert sleep_calls == [5.0, 5.0]
    assert len(runtime.timestamps) == 3
    assert (runtime.timestamps[1] - runtime.timestamps[0]).total_seconds() == 5.0
    assert (runtime.timestamps[2] - runtime.timestamps[0]).total_seconds() == 10.0


def test_python_m_yumeoriでCLIを起動できる() -> None:
    log_dir = Path("test-output") / f"python-module-{uuid4().hex}"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "yumeori",
            "run",
            "--log-dir",
            str(log_dir),
            "--ticks",
            "1",
            "--tick-seconds",
            "0.001",
            "--real-time",
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert "1 ticks completed" in result.stdout
    assert (log_dir / "2026-05.jsonl").exists()


def test_runはseed_memoryからspontaneous_recallをlogに書く() -> None:
    log_dir = Path("test-output") / f"cli-spontaneous-{uuid4().hex}"
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "run",
            "--log-dir",
            str(log_dir),
            "--ticks",
            "1",
            "--timestamp",
            "2026-01-01T00:00:00Z",
            "--seed-memory",
            "pressure low recovery low valence positive",
            "--spontaneous-rate",
            "1",
            "--rng-seed",
            "7",
        ],
    )

    assert result.exit_code == 0
    assert '"kind":"spontaneous_recall"' in (log_dir / "2026-01.jsonl").read_text(encoding="utf-8")


def test_runは未知のembedding_backendを拒否する() -> None:
    log_dir = Path("test-output") / f"cli-embedding-backend-{uuid4().hex}"
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "run",
            "--log-dir",
            str(log_dir),
            "--ticks",
            "1",
            "--embedding-backend",
            "unknown",
        ],
    )

    assert result.exit_code != 0
    assert "embedding-backend must be toy or sentence-transformer" in result.output


def test_runは未知のreport_layerを拒否する() -> None:
    log_dir = Path("test-output") / f"cli-report-layer-{uuid4().hex}"
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "run",
            "--log-dir",
            str(log_dir),
            "--ticks",
            "1",
            "--report-layer",
            "unknown",
        ],
    )

    assert result.exit_code != 0
    assert "report-layer must be null or ollama" in result.output


def test_summarizeはlogの主要件数を表示する() -> None:
    log_dir = Path("test-output") / f"cli-summary-{uuid4().hex}"
    logger = JsonlObservationLogger(log_dir)
    logger.append(
        make_event(
            source="substrate",
            kind="tick",
            timestamp=datetime(2026, 1, 1, 0, 0, 0, tzinfo=UTC),
        )
    )
    logger.append(
        make_event(
            source="memory",
            kind="spontaneous_recall",
            timestamp=datetime(2026, 1, 1, 0, 0, 10, tzinfo=UTC),
        )
    )
    runner = CliRunner()

    result = runner.invoke(app, ["summarize", "--log-dir", str(log_dir)])

    assert result.exit_code == 0
    assert "events_total=2" in result.stdout
    assert "ticks=1" in result.stdout
    assert "spontaneous_recall=1" in result.stdout
    assert "recursion_step=0" in result.stdout
    assert "structure_observation=0" in result.stdout
    assert "report_event=0" in result.stdout
    assert "report_error=0" in result.stdout


def test_report_probeはreport_event件数を表示する() -> None:
    log_dir = Path("test-output") / f"cli-report-probe-{uuid4().hex}"
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "report-probe",
            "--log-dir",
            str(log_dir),
            "--timestamp",
            "2026-01-01T00:00:00Z",
            "--response-text",
            "abcde",
            "--max-response-chars",
            "3",
        ],
    )

    assert result.exit_code == 0
    assert "events_total=2" in result.stdout
    assert "report_event=1" in result.stdout
    assert "report_error=0" in result.stdout


def test_llm_preflightはmodel状態を表示する(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_check_ollama_preflight(*, model: str) -> OllamaPreflightResult:
        return OllamaPreflightResult(
            model=model,
            server_ok=True,
            model_found=True,
            installed_models=("phi3:mini",),
        )

    monkeypatch.setattr(cli, "check_ollama_preflight", fake_check_ollama_preflight)
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "llm-preflight",
            "--model",
            "phi3:mini",
        ],
    )

    assert result.exit_code == 0
    assert "ok=true" in result.stdout
    assert "server_ok=true" in result.stdout
    assert "model_found=true" in result.stdout
    assert "installed_model=phi3:mini" in result.stdout
