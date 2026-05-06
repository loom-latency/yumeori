from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from yumeori.embeddings import ToyEmbedding
from yumeori.ethics_control import EthicsControl
from yumeori.indexes import NumpyLinearSearch
from yumeori.log_summary import summarize_log
from yumeori.memory_store import MemoryStore, MemoryStoreConfig
from yumeori.models import JsonValue, RunState
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.report_layer import OllamaReportConfig, OllamaReportLayer, ReportLayer
from yumeori.runtime import YumeoriRuntime
from yumeori.substrate_loop import SimpleSubstrateLoop


@dataclass(frozen=True, slots=True)
class ReportProbeResult:
    event_count: int
    report_event_count: int
    report_error_count: int
    review_state: RunState


class StaticReportClient:
    def __init__(self, response_text: str) -> None:
        self._response_text = response_text

    def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        options: dict[str, JsonValue],
    ) -> object:
        return {"message": {"content": self._response_text}}


class FailingReportLayer:
    def report(self, state: object, prompt: str | None = None) -> None:
        raise RuntimeError("probe failure")


def run_report_probe(
    *,
    log_dir: Path,
    timestamp: datetime,
    response_text: str,
    max_response_chars: int,
    fail: bool = False,
) -> ReportProbeResult:
    report_layer: ReportLayer
    if fail:
        report_layer = FailingReportLayer()
    else:
        report_layer = OllamaReportLayer(
            client=StaticReportClient(response_text),
            config=OllamaReportConfig(
                model="report-probe",
                max_response_chars=max_response_chars,
            ),
            clock=lambda: timestamp,
        )

    runtime = YumeoriRuntime(
        substrate_loop=_build_substrate_loop(),
        logger=JsonlObservationLogger(log_dir),
        ethics_control=EthicsControl(),
        report_layer=report_layer,
        report_interval_ticks=1,
    )
    result = runtime.run_once(timestamp)
    summary = summarize_log(log_dir)
    return ReportProbeResult(
        event_count=len(result.events),
        report_event_count=summary.report_event_events,
        report_error_count=summary.report_error_events,
        review_state=result.review_state,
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
