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

    @property
    def ok(self) -> bool:
        return self.ticks_ok and self.spontaneous_recall_ok


def validate_run(
    log_dir: Path | str,
    expected_ticks: int,
    require_spontaneous_recall: bool = True,
) -> RunValidationResult:
    summary = summarize_log(log_dir)
    return validate_summary(
        summary=summary,
        expected_ticks=expected_ticks,
        require_spontaneous_recall=require_spontaneous_recall,
    )


def validate_summary(
    *,
    summary: LogSummary,
    expected_ticks: int,
    require_spontaneous_recall: bool = True,
) -> RunValidationResult:
    spontaneous_recall_ok = (
        summary.spontaneous_recall_events > 0 if require_spontaneous_recall else True
    )
    return RunValidationResult(
        summary=summary,
        expected_ticks=expected_ticks,
        require_spontaneous_recall=require_spontaneous_recall,
        ticks_ok=summary.tick_events >= expected_ticks,
        spontaneous_recall_ok=spontaneous_recall_ok,
    )
