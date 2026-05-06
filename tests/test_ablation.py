from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from typer.testing import CliRunner

from yumeori.ablation import compare_ablation_results, run_ablation_suite
from yumeori.cli import app


def test_run_ablation_suiteはvariantごとのlogを分けて集計する() -> None:
    log_dir = Path("test-output") / f"ablation-suite-{uuid4().hex}"

    results = run_ablation_suite(
        root_log_dir=log_dir,
        start=datetime(2026, 1, 1, tzinfo=UTC),
        tick_count=2,
        tick_seconds=10.0,
        seed_memory="pressure low recovery low valence positive",
        rng_seed=7,
        structure_subsample=1,
    )

    by_name = {result.variant.name: result.summary for result in results}
    assert by_name["full_toy"].spontaneous_recall_events == 2
    assert by_name["no_spontaneous_recall"].spontaneous_recall_events == 0
    assert by_name["no_recursion_layer"].recursion_step_events == 0
    assert by_name["no_structure_observer"].structure_observation_events == 0


def test_compare_ablation_resultsはfull_toyとの差分を返す() -> None:
    log_dir = Path("test-output") / f"ablation-compare-{uuid4().hex}"
    results = run_ablation_suite(
        root_log_dir=log_dir,
        start=datetime(2026, 1, 1, tzinfo=UTC),
        tick_count=2,
        tick_seconds=10.0,
        seed_memory="pressure low recovery low valence positive",
        rng_seed=7,
        structure_subsample=1,
    )

    rows = compare_ablation_results(results)
    by_name = {row.variant_name: row for row in rows}

    assert by_name["full_toy"].spontaneous_recall_delta == 0
    assert by_name["no_spontaneous_recall"].spontaneous_recall_delta == -2
    assert by_name["no_recursion_layer"].recursion_step_delta == -2
    assert by_name["no_structure_observer"].structure_observation_delta == -2


def test_ablation_smokeコマンドはvariantごとの主要件数を表示する() -> None:
    log_dir = Path("test-output") / f"ablation-cli-{uuid4().hex}"
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "ablation-smoke",
            "--log-dir",
            str(log_dir),
            "--ticks",
            "2",
            "--timestamp",
            "2026-01-01T00:00:00Z",
        ],
    )

    assert result.exit_code == 0
    assert "variant=full_toy" in result.stdout
    assert "variant=no_spontaneous_recall" in result.stdout
    assert "variant=no_recursion_layer" in result.stdout
    assert "variant=no_structure_observer" in result.stdout
    assert "spontaneous_recall_delta=-2" in result.stdout
    assert "recursion_step_delta=-2" in result.stdout
    assert "structure_observation_delta=-2" in result.stdout
