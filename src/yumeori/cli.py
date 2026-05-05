from __future__ import annotations

import random
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer

from yumeori.embeddings import ToyEmbedding
from yumeori.ethics_control import EthicsControl
from yumeori.indexes import NumpyLinearSearch
from yumeori.log_summary import summarize_log
from yumeori.memory_store import MemoryStore, MemoryStoreConfig
from yumeori.models import SubstrateState
from yumeori.observation_db import DuckDbObservationView
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.recursion_layer import RecursionLayer
from yumeori.runtime import RuntimeResult, YumeoriRuntime
from yumeori.structure_observer import StructureObserver, StructureObserverConfig
from yumeori.substrate_loop import SimpleSubstrateLoop

app = typer.Typer(help="Yumeori runtime CLI")


@app.callback()
def main() -> None:
    """Yumeori runtime CLI."""


@app.command("run-once")
def run_once(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="観察ログを書き込む directory。"),
    ] = Path("observations"),
    timestamp: Annotated[
        str | None,
        typer.Option("--timestamp", help="ISO 8601 timestamp。未指定なら現在時刻。"),
    ] = None,
) -> None:
    now = _parse_timestamp(timestamp)
    runtime = _build_runtime(log_dir=log_dir, now=now)
    result = runtime.run_once(now)
    typer.echo(f"{len(result.events)} events logged")
    typer.echo(f"review_state={result.review_state}")


@app.command("run")
def run(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="観察ログを書き込む directory。"),
    ] = Path("observations"),
    ticks: Annotated[int, typer.Option("--ticks", min=1, help="実行する tick 数。")] = 1,
    tick_seconds: Annotated[
        float,
        typer.Option("--tick-seconds", min=0.001, help="tick 間隔の秒数。"),
    ] = 10.0,
    timestamp: Annotated[
        str | None,
        typer.Option("--timestamp", help="ISO 8601 timestamp。未指定なら現在時刻。"),
    ] = None,
    seed_memory: Annotated[
        str | None,
        typer.Option("--seed-memory", help="起動時に memory_store へ入れる短い seed。"),
    ] = None,
    rng_seed: Annotated[
        int | None,
        typer.Option("--rng-seed", help="自発想起の再現用 seed。"),
    ] = None,
    spontaneous_rate: Annotated[
        float,
        typer.Option("--spontaneous-rate", min=0.0, max=1.0, help="自発想起の tick ごとの確率。"),
    ] = 0.01,
    real_time: Annotated[
        bool,
        typer.Option("--real-time/--simulated", help="tick 間隔を実時間で待つ。"),
    ] = False,
    recursion_layer: Annotated[
        bool,
        typer.Option("--recursion-layer/--no-recursion-layer", help="recursion_layer を動かす。"),
    ] = False,
    structure_observer: Annotated[
        bool,
        typer.Option(
            "--structure-observer/--no-structure-observer",
            help="structure_observer を動かす。",
        ),
    ] = False,
    structure_subsample: Annotated[
        int,
        typer.Option("--structure-subsample", min=1, help="structure_observer の間引き率。"),
    ] = 100,
) -> None:
    start = _parse_timestamp(timestamp)
    runtime = _build_runtime(
        log_dir=log_dir,
        now=start,
        seed_memory=seed_memory,
        rng_seed=rng_seed,
        spontaneous_rate=spontaneous_rate,
        enable_recursion_layer=recursion_layer,
        enable_structure_observer=structure_observer,
        structure_subsample=structure_subsample,
    )
    if real_time:
        result = _run_real_time(runtime, ticks, tick_seconds)
    else:
        result = runtime.run_ticks(start=start, tick_count=ticks, tick_seconds=tick_seconds)

    typer.echo(f"{ticks} ticks completed")
    typer.echo(f"{len(result.events)} events logged")
    typer.echo(f"review_state={result.review_state}")


@app.command("summarize")
def summarize(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="集計する観察ログ directory。"),
    ] = Path("observations"),
) -> None:
    summary = summarize_log(log_dir)
    typer.echo(f"events_total={summary.total_events}")
    typer.echo(f"ticks={summary.tick_events}")
    typer.echo(f"memory_decay={summary.memory_decay_events}")
    typer.echo(f"spontaneous_recall={summary.spontaneous_recall_events}")
    typer.echo(f"recursion_step={summary.recursion_step_events}")
    typer.echo(f"structure_observation={summary.structure_observation_events}")
    typer.echo(f"review_state_change={summary.review_state_change_events}")
    typer.echo(f"first_timestamp={_format_timestamp(summary.first_timestamp)}")
    typer.echo(f"last_timestamp={_format_timestamp(summary.last_timestamp)}")


@app.command("db-summary")
def db_summary(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="DuckDB へ取り込む観察ログ directory。"),
    ] = Path("observations"),
    db_path: Annotated[
        Path,
        typer.Option("--db-path", help="再構築する DuckDB database file。"),
    ] = Path("observations/events.duckdb"),
) -> None:
    view = DuckDbObservationView(db_path)
    refresh = view.refresh_from_jsonl(log_dir)
    counts = view.count_by_kind()
    typer.echo(f"database_path={refresh.database_path}")
    typer.echo(f"source_files={refresh.source_file_count}")
    typer.echo(f"events_total={refresh.event_count}")
    typer.echo(f"ticks={counts.get('tick', 0)}")
    typer.echo(f"memory_decay={counts.get('memory_decay', 0)}")
    typer.echo(f"spontaneous_recall={counts.get('spontaneous_recall', 0)}")
    typer.echo(f"recursion_step={counts.get('recursion_step', 0)}")
    typer.echo(f"structure_observation={counts.get('structure_observation', 0)}")
    typer.echo(f"review_state_change={counts.get('review_state_change', 0)}")


def _build_runtime(
    log_dir: Path,
    now: datetime,
    seed_memory: str | None = None,
    rng_seed: int | None = None,
    spontaneous_rate: float = 0.01,
    enable_recursion_layer: bool = False,
    enable_structure_observer: bool = False,
    structure_subsample: int = 100,
) -> YumeoriRuntime:
    embedding = ToyEmbedding()
    index = NumpyLinearSearch(embedding.dim)
    rng = random.Random(rng_seed) if rng_seed is not None else None
    memory_store = MemoryStore(
        embedding=embedding,
        index=index,
        config=MemoryStoreConfig(spontaneous_rate=spontaneous_rate),
        rng=rng,
    )
    if seed_memory is not None and seed_memory.strip():
        memory_store.write(seed_memory.strip(), _seed_state(), now)
    return YumeoriRuntime(
        substrate_loop=SimpleSubstrateLoop(memory_store),
        logger=JsonlObservationLogger(log_dir),
        ethics_control=EthicsControl(),
        recursion_layer=RecursionLayer() if enable_recursion_layer else None,
        structure_observer=(
            StructureObserver(StructureObserverConfig(subsample_rate=structure_subsample))
            if enable_structure_observer
            else None
        ),
    )


def _run_real_time(runtime: YumeoriRuntime, ticks: int, tick_seconds: float) -> RuntimeResult:
    latest = runtime.run_once(datetime.now(UTC))
    events = list(latest.events)
    for _tick_index in range(1, ticks):
        time.sleep(tick_seconds)
        latest = runtime.run_once(datetime.now(UTC))
        events.extend(latest.events)
    return RuntimeResult(events=events, review_state=latest.review_state)


def _seed_state() -> SubstrateState:
    return SubstrateState(
        maintenance_pressure=0.0,
        recovery_need=0.0,
        valence_proxy=0.0,
        arousal_proxy=0.2,
        instability_index=0.0,
    )


def _parse_timestamp(value: str | None) -> datetime:
    if value is None:
        return datetime.now(UTC)
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def _format_timestamp(value: datetime | None) -> str:
    if value is None:
        return ""
    return value.isoformat()
