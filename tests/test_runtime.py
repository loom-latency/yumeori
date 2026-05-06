from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from yumeori.embeddings import ToyEmbedding
from yumeori.ethics_control import EthicsControl
from yumeori.events import make_event
from yumeori.indexes import NumpyLinearSearch
from yumeori.memory_store import MemoryStore, MemoryStoreConfig
from yumeori.models import Event
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.runtime import YumeoriRuntime
from yumeori.substrate_loop import SimpleSubstrateLoop


class FakeReportLayer:
    def __init__(self) -> None:
        self.states: list[object] = []

    def report(self, state: object, prompt: str | None = None) -> Event:
        self.states.append(state)
        return make_event(
            source="report",
            kind="report_event",
            timestamp=datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
            payload={
                "report_trace_id": "trace-1",
                "prompt_length": 1,
                "response_length": 2,
                "response_text": "ok",
            },
        )


class FailingReportLayer:
    def report(self, state: object, prompt: str | None = None) -> Event:
        raise ValueError("private runtime detail")


def test_runtimeはreport_intervalごとにreport_eventを書く() -> None:
    now = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    log_dir = Path("test-output") / f"runtime-report-{uuid4().hex}"
    report_layer = FakeReportLayer()
    runtime = YumeoriRuntime(
        substrate_loop=_build_substrate_loop(),
        logger=JsonlObservationLogger(log_dir),
        ethics_control=EthicsControl(),
        report_layer=report_layer,
        report_interval_ticks=1,
    )

    result = runtime.run_once(now)

    assert [event.kind for event in result.events] == ["tick", "report_event"]
    assert len(report_layer.states) == 1
    assert '"kind":"report_event"' in (log_dir / "2026-01.jsonl").read_text(encoding="utf-8")


def test_runtimeはreport_layer失敗をerror_eventにして継続する() -> None:
    now = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    log_dir = Path("test-output") / f"runtime-report-error-{uuid4().hex}"
    runtime = YumeoriRuntime(
        substrate_loop=_build_substrate_loop(),
        logger=JsonlObservationLogger(log_dir),
        ethics_control=EthicsControl(),
        report_layer=FailingReportLayer(),
        report_interval_ticks=1,
    )

    result = runtime.run_once(now)
    log_text = (log_dir / "2026-01.jsonl").read_text(encoding="utf-8")

    assert [event.kind for event in result.events] == [
        "tick",
        "report_error",
        "review_state_change",
    ]
    assert result.events[1].risk_level == "warning"
    assert result.events[1].payload == {"error_type": "ValueError"}
    assert "private runtime detail" not in log_text


def test_runtimeはreport_intervalが0なら拒否する() -> None:
    with pytest.raises(ValueError):
        YumeoriRuntime(
            substrate_loop=_build_substrate_loop(),
            logger=JsonlObservationLogger(Path("test-output") / f"runtime-invalid-{uuid4().hex}"),
            ethics_control=EthicsControl(),
            report_layer=FakeReportLayer(),
            report_interval_ticks=0,
        )


def _build_substrate_loop() -> SimpleSubstrateLoop:
    embedding = ToyEmbedding(dimensions=4)
    return SimpleSubstrateLoop(
        MemoryStore(
            embedding=embedding,
            index=NumpyLinearSearch(embedding.dim),
            config=MemoryStoreConfig(spontaneous_rate=0.0),
        )
    )
