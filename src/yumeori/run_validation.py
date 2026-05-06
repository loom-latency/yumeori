from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from yumeori.log_summary import LogSummary, summarize_log


@dataclass(frozen=True, slots=True)
class RunValidationResult:
    summary: LogSummary
    expected_ticks: int
    require_spontaneous_recall: bool
    ticks_ok: bool
    spontaneous_recall_ok: bool
    stderr_checked: bool = False
    stderr_exists: bool = False
    stderr_bytes: int = 0
    stderr_ok: bool = True
    exit_code_checked: bool = False
    exit_code_exists: bool = False
    exit_code: int | None = None
    exit_code_ok: bool = True

    @property
    def ok(self) -> bool:
        return self.ticks_ok and self.spontaneous_recall_ok and self.stderr_ok and self.exit_code_ok


def validate_run(
    log_dir: Path | str,
    expected_ticks: int,
    require_spontaneous_recall: bool = True,
    stderr_path: Path | str | None = None,
    exit_code_path: Path | str | None = None,
    require_exit_code: bool = False,
) -> RunValidationResult:
    summary = summarize_log(log_dir)
    return validate_summary(
        summary=summary,
        expected_ticks=expected_ticks,
        require_spontaneous_recall=require_spontaneous_recall,
        stderr_path=stderr_path,
        exit_code_path=exit_code_path,
        require_exit_code=require_exit_code,
    )


def validate_summary(
    *,
    summary: LogSummary,
    expected_ticks: int,
    require_spontaneous_recall: bool = True,
    stderr_path: Path | str | None = None,
    exit_code_path: Path | str | None = None,
    require_exit_code: bool = False,
) -> RunValidationResult:
    spontaneous_recall_ok = (
        summary.spontaneous_recall_events > 0 if require_spontaneous_recall else True
    )
    stderr_result = _validate_stderr(stderr_path)
    exit_code_result = _validate_exit_code(exit_code_path, require_exit_code)
    return RunValidationResult(
        summary=summary,
        expected_ticks=expected_ticks,
        require_spontaneous_recall=require_spontaneous_recall,
        ticks_ok=summary.tick_events >= expected_ticks,
        spontaneous_recall_ok=spontaneous_recall_ok,
        stderr_checked=stderr_result.checked,
        stderr_exists=stderr_result.exists,
        stderr_bytes=stderr_result.byte_count,
        stderr_ok=stderr_result.ok,
        exit_code_checked=exit_code_result.checked,
        exit_code_exists=exit_code_result.exists,
        exit_code=exit_code_result.exit_code,
        exit_code_ok=exit_code_result.ok,
    )


@dataclass(frozen=True, slots=True)
class _StderrValidation:
    checked: bool
    exists: bool
    byte_count: int
    ok: bool


@dataclass(frozen=True, slots=True)
class _ExitCodeValidation:
    checked: bool
    exists: bool
    exit_code: int | None
    ok: bool


def _validate_stderr(stderr_path: Path | str | None) -> _StderrValidation:
    if stderr_path is None:
        return _StderrValidation(checked=False, exists=False, byte_count=0, ok=True)
    path = Path(stderr_path)
    if not path.exists():
        return _StderrValidation(checked=True, exists=False, byte_count=0, ok=False)
    byte_count = path.stat().st_size
    return _StderrValidation(
        checked=True,
        exists=True,
        byte_count=byte_count,
        ok=byte_count == 0,
    )


def _validate_exit_code(
    exit_code_path: Path | str | None,
    require_exit_code: bool,
) -> _ExitCodeValidation:
    if exit_code_path is None:
        return _ExitCodeValidation(checked=False, exists=False, exit_code=None, ok=True)
    path = Path(exit_code_path)
    if not path.exists():
        return _ExitCodeValidation(
            checked=True,
            exists=False,
            exit_code=None,
            ok=not require_exit_code,
        )
    exit_code = _read_exit_code(path)
    return _ExitCodeValidation(
        checked=True,
        exists=True,
        exit_code=exit_code,
        ok=exit_code == 0,
    )


def _read_exit_code(path: Path) -> int | None:
    raw = path.read_text(encoding="utf-8").strip()
    try:
        return int(raw)
    except ValueError:
        return None
