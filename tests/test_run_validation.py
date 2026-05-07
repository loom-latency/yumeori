from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from typer.testing import CliRunner

from yumeori.cli import app
from yumeori.events import make_event
from yumeori.log_summary import summarize_events
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.run_validation import (
    get_run_validation_profile,
    validate_phase1_24h_suite,
    validate_summary,
)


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


def test_validate_summaryは実経過秒数を満たすとokになる() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    summary = summarize_events(
        [
            make_event(
                source="substrate",
                kind="tick",
                timestamp=start,
            ),
            make_event(
                source="memory",
                kind="spontaneous_recall",
                timestamp=start + timedelta(seconds=20),
            ),
        ]
    )

    result = validate_summary(summary=summary, expected_ticks=1, min_elapsed_seconds=10.0)

    assert result.ok is True
    assert result.elapsed.checked is True
    assert result.elapsed.elapsed_seconds == 20.0
    assert result.elapsed.ok is True


def test_validate_summaryは実経過秒数が足りないとngになる() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    summary = summarize_events(
        [
            make_event(
                source="substrate",
                kind="tick",
                timestamp=start,
            ),
            make_event(
                source="memory",
                kind="spontaneous_recall",
                timestamp=start + timedelta(seconds=20),
            ),
        ]
    )

    result = validate_summary(summary=summary, expected_ticks=1, min_elapsed_seconds=30.0)

    assert result.ok is False
    assert result.elapsed.elapsed_seconds == 20.0
    assert result.elapsed.ok is False


def test_validate_summaryは必須kindがあるとokになる() -> None:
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
            make_event(
                source="recursion",
                kind="recursion_step",
                timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            ),
        ]
    )

    result = validate_summary(
        summary=summary,
        expected_ticks=1,
        required_kinds=("recursion_step",),
    )

    assert result.ok is True
    assert result.required_kinds_ok is True
    assert result.required_kinds[0].count == 1


def test_validate_summaryは必須kindが無いとngになる() -> None:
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

    result = validate_summary(
        summary=summary,
        expected_ticks=1,
        required_kinds=("recursion_step",),
    )

    assert result.ok is False
    assert result.required_kinds_ok is False
    assert result.required_kinds[0].count == 0


def test_validate_summaryは禁止kindが無いとokになる() -> None:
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

    result = validate_summary(
        summary=summary,
        expected_ticks=1,
        forbidden_kinds=("report_error",),
    )

    assert result.ok is True
    assert result.forbidden_kinds_ok is True
    assert result.forbidden_kinds[0].count == 0


def test_validate_summaryは禁止kindがあるとngになる() -> None:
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
            make_event(
                source="report",
                kind="report_error",
                timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            ),
        ]
    )

    result = validate_summary(
        summary=summary,
        expected_ticks=1,
        forbidden_kinds=("report_error",),
    )

    assert result.ok is False
    assert result.forbidden_kinds_ok is False
    assert result.forbidden_kinds[0].count == 1


def test_validate_summaryは最低kind件数を満たすとokになる() -> None:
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
            make_event(
                source="report",
                kind="report_event",
                timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            ),
            make_event(
                source="report",
                kind="report_event",
                timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            ),
        ]
    )

    result = validate_summary(
        summary=summary,
        expected_ticks=1,
        min_kind_counts=(("report_event", 2),),
    )

    assert result.ok is True
    assert result.min_kind_counts_ok is True
    assert result.min_kind_counts[0].count == 2


def test_validate_summaryは最低kind件数を満たさないとngになる() -> None:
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
            make_event(
                source="report",
                kind="report_event",
                timestamp=datetime(2026, 1, 1, tzinfo=UTC),
            ),
        ]
    )

    result = validate_summary(
        summary=summary,
        expected_ticks=1,
        min_kind_counts=(("report_event", 2),),
    )

    assert result.ok is False
    assert result.min_kind_counts_ok is False
    assert result.min_kind_counts[0].count == 1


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


def test_validate_runコマンドは実経過秒数を表示する() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    log_dir = Path("test-output") / f"validate-run-elapsed-{uuid4().hex}"
    logger = JsonlObservationLogger(log_dir)
    logger.append(
        make_event(
            source="substrate",
            kind="tick",
            timestamp=start,
        )
    )
    logger.append(
        make_event(
            source="memory",
            kind="spontaneous_recall",
            timestamp=start + timedelta(seconds=20),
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
            "--min-elapsed-seconds",
            "30",
        ],
    )

    assert result.exit_code == 1
    assert "elapsed_checked=true" in result.stdout
    assert "elapsed_seconds=20.000" in result.stdout
    assert "min_elapsed_seconds=30.000" in result.stdout
    assert "elapsed_ok=false" in result.stdout


def test_validate_runコマンドはstdout文字列を検証する() -> None:
    log_dir = Path("test-output") / f"validate-run-stdout-{uuid4().hex}"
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
    (log_dir / "stdout.log").write_text(
        "1 ticks completed\nreview_state=active\n",
        encoding="utf-8",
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
            "--require-stdout-substring",
            "1 ticks completed",
            "--require-stdout-substring",
            "review_state=active",
        ],
    )

    assert result.exit_code == 0
    assert "stdout_checked=true" in result.stdout
    assert "stdout_ok=true" in result.stdout


def test_validate_runコマンドはutf16のstdout文字列を検証する() -> None:
    log_dir = Path("test-output") / f"validate-run-stdout-utf16-{uuid4().hex}"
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
    (log_dir / "stdout.log").write_text(
        "1 ticks completed\nreview_state=active\n",
        encoding="utf-16",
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
            "--require-stdout-substring",
            "1 ticks completed",
            "--require-stdout-substring",
            "review_state=active",
        ],
    )

    assert result.exit_code == 0
    assert "stdout_checked=true" in result.stdout
    assert "stdout_ok=true" in result.stdout


def test_validate_runコマンドはstdout文字列欠落で失敗する() -> None:
    log_dir = Path("test-output") / f"validate-run-stdout-missing-{uuid4().hex}"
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
    (log_dir / "stdout.log").write_text("1 ticks completed\n", encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-run",
            "--log-dir",
            str(log_dir),
            "--expected-ticks",
            "1",
            "--require-stdout-substring",
            "review_state=active",
        ],
    )

    assert result.exit_code == 1
    assert "stdout_ok=false" in result.stdout
    assert "stdout_missing_substrings=1" in result.stdout
    assert "stdout_missing_substring=review_state=active" in result.stdout


def test_validate_runコマンドは必須kindを表示する() -> None:
    log_dir = Path("test-output") / f"validate-run-kind-{uuid4().hex}"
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
    logger.append(
        make_event(
            source="recursion",
            kind="recursion_step",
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
            "--require-kind",
            "recursion_step",
        ],
    )

    assert result.exit_code == 0
    assert "required_kinds_ok=true" in result.stdout
    assert "required_kind=recursion_step count=1 ok=true" in result.stdout


def test_validate_runコマンドは禁止kindを表示する() -> None:
    log_dir = Path("test-output") / f"validate-run-forbidden-kind-{uuid4().hex}"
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
    logger.append(
        make_event(
            source="report",
            kind="report_error",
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
            "--forbid-kind",
            "report_error",
        ],
    )

    assert result.exit_code == 1
    assert "forbidden_kinds_ok=false" in result.stdout
    assert "forbidden_kind=report_error count=1 ok=false" in result.stdout


def test_validate_runコマンドは最低kind件数を表示する() -> None:
    log_dir = Path("test-output") / f"validate-run-min-kind-{uuid4().hex}"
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
    logger.append(
        make_event(
            source="report",
            kind="report_event",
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
            "--min-kind-count",
            "report_event=2",
        ],
    )

    assert result.exit_code == 1
    assert "min_kind_counts_ok=false" in result.stdout
    assert "min_kind_count=report_event min_count=2 count=1 ok=false" in result.stdout


def test_get_run_validation_profileはphase1c条件を返す() -> None:
    profile = get_run_validation_profile("phase1c-24h")

    assert profile.expected_ticks == 8640
    assert profile.min_elapsed_seconds == 86300.0
    assert profile.require_exit_code is True
    assert profile.forbidden_kinds == ("report_error", "review_state_change")
    assert profile.required_stdout_substrings == (
        "8640 ticks completed",
        "review_state=active",
    )
    assert ("report_event", 9) in profile.min_kind_counts
    assert (
        "Warning: You are sending unauthenticated requests" in profile.allowed_stderr_substrings[0]
    )
    assert profile.require_preflight is True
    assert profile.expected_preflight_model == "phi3:mini"


def test_validate_profileコマンドはphase1c条件を表示する() -> None:
    log_dir = Path("test-output") / f"validate-profile-phase1c-{uuid4().hex}"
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
    logger.append(
        make_event(
            source="recursion",
            kind="recursion_step",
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
    logger.append(
        make_event(
            source="report",
            kind="report_event",
            timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        )
    )
    (log_dir / "preflight.log").write_text(
        "\n".join(
            (
                "ok=true",
                "server_ok=true",
                "model=phi3:mini",
                "model_found=true",
            )
        ),
        encoding="utf-8",
    )
    (log_dir / "stdout.log").write_text(
        "8640 ticks completed\nreview_state=active\n",
        encoding="utf-8",
    )
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-profile",
            "--profile",
            "phase1c-24h",
            "--log-dir",
            str(log_dir),
        ],
    )

    assert result.exit_code == 1
    assert "profile=phase1c-24h" in result.stdout
    assert "expected_ticks=8640" in result.stdout
    assert "elapsed_checked=true" in result.stdout
    assert "elapsed_ok=false" in result.stdout
    assert "stdout_checked=true" in result.stdout
    assert "stdout_ok=true" in result.stdout
    assert "exit_code_checked=true" in result.stdout
    assert "exit_code_exists=false" in result.stdout
    assert "forbidden_kind=report_error count=0 ok=true" in result.stdout
    assert "forbidden_kind=review_state_change count=0 ok=true" in result.stdout
    assert "min_kind_count=report_event min_count=9 count=1 ok=false" in result.stdout
    assert "preflight_checked=true" in result.stdout
    assert "preflight_ok=true" in result.stdout


def test_validate_profileコマンドはreview_state_changeを禁止する() -> None:
    log_dir = Path("test-output") / f"validate-profile-review-state-{uuid4().hex}"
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
    logger.append(
        make_event(
            source="ethics",
            kind="review_state_change",
            timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        )
    )
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-profile",
            "--profile",
            "phase1a-24h",
            "--log-dir",
            str(log_dir),
        ],
    )

    assert result.exit_code == 1
    assert "forbidden_kind=review_state_change count=1 ok=false" in result.stdout


def test_validate_profileコマンドはexit_codeを既定で要求する() -> None:
    log_dir = Path("test-output") / f"validate-profile-exit-code-{uuid4().hex}"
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
            "validate-profile",
            "--profile",
            "phase1a-24h",
            "--log-dir",
            str(log_dir),
        ],
    )

    assert result.exit_code == 1
    assert "exit_code_checked=true" in result.stdout
    assert "exit_code_exists=false" in result.stdout
    assert "exit_code_ok=false" in result.stdout


def test_validate_profileコマンドはphase1c_preflight欠落で失敗する() -> None:
    log_dir = Path("test-output") / f"validate-profile-phase1c-missing-preflight-{uuid4().hex}"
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
            "validate-profile",
            "--profile",
            "phase1c-24h",
            "--log-dir",
            str(log_dir),
        ],
    )

    assert result.exit_code == 1
    assert "preflight_checked=true" in result.stdout
    assert "preflight_exists=false" in result.stdout
    assert "preflight_ok=false" in result.stdout


def test_validate_phase1_24h_suiteはphaseごとのprofileを固定する() -> None:
    root_dir = Path("test-output") / f"validate-phase1-suite-{uuid4().hex}"
    phase1a_log_dir = root_dir / "phase1a"
    phase1b_log_dir = root_dir / "phase1b"
    phase1c_log_dir = root_dir / "phase1c"
    for log_dir in (phase1a_log_dir, phase1b_log_dir, phase1c_log_dir):
        _write_minimal_validation_log(log_dir)

    suite = validate_phase1_24h_suite(
        phase1a_log_dir=phase1a_log_dir,
        phase1b_log_dir=phase1b_log_dir,
        phase1c_log_dir=phase1c_log_dir,
    )

    assert suite.ok is False
    assert tuple((item.phase, item.profile_name) for item in suite.items) == (
        ("1a", "phase1a-24h"),
        ("1b", "phase1b-24h"),
        ("1c", "phase1c-24h"),
    )


def test_validate_phase1_24hコマンドは全phaseの概要を表示する() -> None:
    root_dir = Path("test-output") / f"validate-phase1-command-{uuid4().hex}"
    phase1a_log_dir = root_dir / "phase1a"
    phase1b_log_dir = root_dir / "phase1b"
    phase1c_log_dir = root_dir / "phase1c"
    for log_dir in (phase1a_log_dir, phase1b_log_dir, phase1c_log_dir):
        _write_minimal_validation_log(log_dir)
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-phase1-24h",
            "--phase1a-log-dir",
            str(phase1a_log_dir),
            "--phase1b-log-dir",
            str(phase1b_log_dir),
            "--phase1c-log-dir",
            str(phase1c_log_dir),
        ],
    )

    assert result.exit_code == 1
    assert "phase=1a profile=phase1a-24h" in result.stdout
    assert "phase=1b profile=phase1b-24h" in result.stdout
    assert "phase=1c profile=phase1c-24h" in result.stdout
    assert "all_ok=false" in result.stdout


def test_validate_runコマンドはpreflight_model不一致で失敗する() -> None:
    log_dir = Path("test-output") / f"validate-run-preflight-model-{uuid4().hex}"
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
    (log_dir / "preflight.log").write_text(
        "\n".join(
            (
                "ok=true",
                "server_ok=true",
                "model=llama3.2:latest",
                "model_found=true",
            )
        ),
        encoding="utf-8",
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
            "--require-preflight",
            "--expected-preflight-model",
            "phi3:mini",
        ],
    )

    assert result.exit_code == 1
    assert "preflight_model=llama3.2:latest" in result.stdout
    assert "preflight_model_ok=false" in result.stdout
    assert "preflight_ok=false" in result.stdout


def test_validate_profileコマンドはphase1b既知stderrを許容する() -> None:
    log_dir = Path("test-output") / f"validate-profile-phase1b-stderr-{uuid4().hex}"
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
    logger.append(
        make_event(
            source="recursion",
            kind="recursion_step",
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
    (log_dir / "stderr.log").write_text(
        "\n".join(
            (
                "   Building yumeori @ file:///app",
                "      Built yumeori @ file:///app",
                "Uninstalled 1 package in 26ms",
                "Installed 1 package in 18ms",
                "Warning: You are sending unauthenticated requests to the HF Hub.",
            )
        ),
        encoding="utf-8",
    )
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-profile",
            "--profile",
            "phase1b-24h",
            "--log-dir",
            str(log_dir),
        ],
    )

    assert result.exit_code == 1
    assert "stderr_checked=true" in result.stdout
    assert "stderr_ok=true" in result.stdout


def test_validate_runコマンドは既定stderr_logを検証する() -> None:
    log_dir = Path("test-output") / f"validate-run-default-stderr-{uuid4().hex}"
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
    (log_dir / "stderr.log").write_text("error", encoding="utf-8")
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

    assert result.exit_code == 1
    assert "stderr_checked=true" in result.stdout
    assert "stderr_ok=false" in result.stdout


def test_validate_runコマンドは既定exit_codeを検証する() -> None:
    log_dir = Path("test-output") / f"validate-run-default-exit-code-{uuid4().hex}"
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
    (log_dir / "exit-code.txt").write_text("0", encoding="utf-8")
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
    assert "exit_code_checked=true" in result.stdout
    assert "exit_code=0" in result.stdout


def test_validate_runコマンドはrequire_exit_code指定時に既定パス欠落で失敗する() -> None:
    log_dir = Path("test-output") / f"validate-run-missing-default-exit-code-{uuid4().hex}"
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
            "--require-exit-code",
        ],
    )

    assert result.exit_code == 1
    assert "exit_code_checked=true" in result.stdout
    assert "exit_code_exists=false" in result.stdout


def test_validate_runコマンドはstderrとexit_codeも検証する() -> None:
    root_dir = Path("test-output") / f"validate-run-artifacts-{uuid4().hex}"
    log_dir = root_dir / "logs"
    stderr_path = root_dir / "stderr.log"
    exit_code_path = root_dir / "exit-code.txt"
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
    root_dir.mkdir(parents=True, exist_ok=True)
    stderr_path.write_text("", encoding="utf-8")
    exit_code_path.write_text("0", encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-run",
            "--log-dir",
            str(log_dir),
            "--expected-ticks",
            "1",
            "--stderr-path",
            str(stderr_path),
            "--exit-code-path",
            str(exit_code_path),
            "--require-exit-code",
        ],
    )

    assert result.exit_code == 0
    assert "stderr_checked=true" in result.stdout
    assert "stderr_ok=true" in result.stdout
    assert "exit_code_exists=true" in result.stdout
    assert "exit_code=0" in result.stdout
    assert "exit_code_ok=true" in result.stdout


def test_validate_runコマンドは許容済みstderrなら成功する() -> None:
    root_dir = Path("test-output") / f"validate-run-allowed-stderr-{uuid4().hex}"
    log_dir = root_dir / "logs"
    stderr_path = root_dir / "stderr.log"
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
    root_dir.mkdir(parents=True, exist_ok=True)
    stderr_path.write_text("Warning: You are sending unauthenticated requests\n", encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-run",
            "--log-dir",
            str(log_dir),
            "--expected-ticks",
            "1",
            "--stderr-path",
            str(stderr_path),
            "--allowed-stderr-substring",
            "Warning: You are sending unauthenticated requests",
        ],
    )

    assert result.exit_code == 0
    assert "stderr_unexpected_lines=0" in result.stdout
    assert "stderr_ok=true" in result.stdout


def test_validate_runコマンドはstderr出力があると失敗する() -> None:
    root_dir = Path("test-output") / f"validate-run-stderr-{uuid4().hex}"
    log_dir = root_dir / "logs"
    stderr_path = root_dir / "stderr.log"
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
    root_dir.mkdir(parents=True, exist_ok=True)
    stderr_path.write_text("error", encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "validate-run",
            "--log-dir",
            str(log_dir),
            "--expected-ticks",
            "1",
            "--stderr-path",
            str(stderr_path),
        ],
    )

    assert result.exit_code == 1
    assert "ok=false" in result.stdout
    assert "stderr_ok=false" in result.stdout
    assert "stderr_unexpected_lines=1" in result.stdout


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


def _write_minimal_validation_log(log_dir: Path) -> None:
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
