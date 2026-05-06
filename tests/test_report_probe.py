from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from yumeori.report_probe import run_report_probe


def test_report_probeはreport_eventを記録する() -> None:
    log_dir = Path("test-output") / f"report-probe-{uuid4().hex}"
    timestamp = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)

    result = run_report_probe(
        log_dir=log_dir,
        timestamp=timestamp,
        response_text="abcde",
        max_response_chars=3,
    )
    log_text = (log_dir / "2026-01.jsonl").read_text(encoding="utf-8")

    assert result.event_count == 2
    assert result.report_event_count == 1
    assert result.report_error_count == 0
    assert result.review_state == "active"
    assert '"response_text":"abc"' in log_text
    assert '"response_truncated":true' in log_text


def test_report_probeは失敗時にreport_errorを記録する() -> None:
    log_dir = Path("test-output") / f"report-probe-error-{uuid4().hex}"
    timestamp = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)

    result = run_report_probe(
        log_dir=log_dir,
        timestamp=timestamp,
        response_text="unused",
        max_response_chars=3,
        fail=True,
    )
    log_text = (log_dir / "2026-01.jsonl").read_text(encoding="utf-8")

    assert result.event_count == 3
    assert result.report_event_count == 0
    assert result.report_error_count == 1
    assert result.review_state == "review_required"
    assert '"error_type":"RuntimeError"' in log_text
    assert "probe failure" not in log_text
