from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated

import typer

from yumeori.ablation import compare_ablation_results, run_ablation_suite
from yumeori.log_summary import summarize_log
from yumeori.observation_db import DuckDbObservationView
from yumeori.ollama_preflight import check_ollama_preflight
from yumeori.recursion_probe import run_recursion_probe
from yumeori.report_probe import run_report_probe
from yumeori.run_validation import (
    RunProfileSuiteItem,
    RunValidationResult,
    validate_phase1_24h_suite,
    validate_profile,
    validate_run,
)
from yumeori.runtime import RuntimeResult, YumeoriRuntime
from yumeori.runtime_factory import (
    DEFAULT_OLLAMA_REPORT_MODEL,
    DEFAULT_SENTENCE_TRANSFORMER_MODEL,
    EmbeddingBackend,
    ReportBackend,
    RuntimeFactoryConfig,
    build_runtime,
)
from yumeori.structure_probe import run_structure_probe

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
    runtime = build_runtime(RuntimeFactoryConfig(log_dir=log_dir, now=now))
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
    embedding_backend: Annotated[
        str,
        typer.Option(
            "--embedding-backend",
            help="memory_store の embedding/index backend。toy または sentence-transformer。",
        ),
    ] = "toy",
    embedding_model: Annotated[
        str,
        typer.Option("--embedding-model", help="sentence-transformer backend の model 名。"),
    ] = DEFAULT_SENTENCE_TRANSFORMER_MODEL,
    embedding_device: Annotated[
        str | None,
        typer.Option("--embedding-device", help="sentence-transformer backend の device。"),
    ] = None,
    report_layer: Annotated[
        str,
        typer.Option("--report-layer", help="report_layer backend。null または ollama。"),
    ] = "null",
    report_interval_ticks: Annotated[
        int,
        typer.Option("--report-interval-ticks", min=1, help="report_event を作る tick 間隔。"),
    ] = 1000,
    report_model: Annotated[
        str,
        typer.Option("--report-model", help="ollama report_layer の local model 名。"),
    ] = DEFAULT_OLLAMA_REPORT_MODEL,
    report_num_predict: Annotated[
        int,
        typer.Option("--report-num-predict", min=1, help="report_layer の最大生成 token 数。"),
    ] = 256,
) -> None:
    start = _parse_timestamp(timestamp)
    runtime = build_runtime(
        RuntimeFactoryConfig(
            log_dir=log_dir,
            now=start,
            seed_memory=seed_memory,
            rng_seed=rng_seed,
            spontaneous_rate=spontaneous_rate,
            enable_recursion_layer=recursion_layer,
            enable_structure_observer=structure_observer,
            structure_subsample=structure_subsample,
            embedding_backend=_parse_embedding_backend(embedding_backend),
            embedding_model=embedding_model,
            embedding_device=embedding_device,
            report_backend=_parse_report_backend(report_layer),
            report_interval_ticks=report_interval_ticks,
            report_model=report_model,
            report_num_predict=report_num_predict,
        )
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
    typer.echo(f"report_event={summary.report_event_events}")
    typer.echo(f"report_error={summary.report_error_events}")
    typer.echo(f"review_state_change={summary.review_state_change_events}")
    typer.echo(f"first_timestamp={_format_timestamp(summary.first_timestamp)}")
    typer.echo(f"last_timestamp={_format_timestamp(summary.last_timestamp)}")


@app.command("validate-run")
def validate_run_command(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="検証する観察ログ directory。"),
    ] = Path("observations"),
    expected_ticks: Annotated[
        int,
        typer.Option("--expected-ticks", min=1, help="必要な tick 数。"),
    ] = 8640,
    min_elapsed_seconds: Annotated[
        float | None,
        typer.Option("--min-elapsed-seconds", min=0.0, help="必要な log 上の実経過秒数。"),
    ] = None,
    require_spontaneous_recall: Annotated[
        bool,
        typer.Option(
            "--require-spontaneous-recall/--allow-zero-spontaneous-recall",
            help="自発想起が1件以上あることを要求する。",
        ),
    ] = True,
    required_kind: Annotated[
        list[str] | None,
        typer.Option("--require-kind", help="1件以上必要な event kind。複数指定可。"),
    ] = None,
    forbidden_kind: Annotated[
        list[str] | None,
        typer.Option("--forbid-kind", help="出てはいけない event kind。複数指定可。"),
    ] = None,
    min_kind_count: Annotated[
        list[str] | None,
        typer.Option(
            "--min-kind-count",
            help="最低件数を要求する event kind。形式は kind=count。複数指定可。",
        ),
    ] = None,
    stdout_path: Annotated[
        Path | None,
        typer.Option("--stdout-path", help="stdout log file。指定時は必要な文字列を検証する。"),
    ] = None,
    required_stdout_substring: Annotated[
        list[str] | None,
        typer.Option(
            "--require-stdout-substring",
            help="stdout に必要な文字列。複数指定可。",
        ),
    ] = None,
    stderr_path: Annotated[
        Path | None,
        typer.Option("--stderr-path", help="stderr log file。指定時は空であることを検証する。"),
    ] = None,
    allowed_stderr_substring: Annotated[
        list[str] | None,
        typer.Option(
            "--allowed-stderr-substring",
            help="stderr に出ても許容する文字列。複数指定可。",
        ),
    ] = None,
    exit_code_path: Annotated[
        Path | None,
        typer.Option(
            "--exit-code-path", help="exit code file。存在する場合は 0 であることを検証する。"
        ),
    ] = None,
    require_exit_code: Annotated[
        bool,
        typer.Option(
            "--require-exit-code/--allow-missing-exit-code",
            help="exit code file の存在を要求する。",
        ),
    ] = False,
    preflight_path: Annotated[
        Path | None,
        typer.Option("--preflight-path", help="preflight log file。指定時は ok=true を検証する。"),
    ] = None,
    require_preflight: Annotated[
        bool,
        typer.Option(
            "--require-preflight/--allow-missing-preflight",
            help="preflight log file の存在を要求する。",
        ),
    ] = False,
    expected_preflight_model: Annotated[
        str | None,
        typer.Option("--expected-preflight-model", help="preflight log の model 期待値。"),
    ] = None,
) -> None:
    result = validate_run(
        log_dir=log_dir,
        expected_ticks=expected_ticks,
        min_elapsed_seconds=min_elapsed_seconds,
        require_spontaneous_recall=require_spontaneous_recall,
        required_kinds=tuple(required_kind or ()),
        forbidden_kinds=tuple(forbidden_kind or ()),
        min_kind_counts=tuple(
            _parse_kind_count_requirement(value) for value in (min_kind_count or ())
        ),
        stdout_path=stdout_path,
        required_stdout_substrings=tuple(required_stdout_substring or ()),
        stderr_path=stderr_path,
        allowed_stderr_substrings=tuple(allowed_stderr_substring or ()),
        exit_code_path=exit_code_path,
        require_exit_code=require_exit_code,
        preflight_path=preflight_path,
        require_preflight=require_preflight,
        expected_preflight_model=expected_preflight_model,
    )
    typer.echo(f"ok={_format_bool(result.ok)}")
    typer.echo(f"ticks={result.summary.tick_events}")
    typer.echo(f"expected_ticks={result.expected_ticks}")
    typer.echo(f"ticks_ok={_format_bool(result.ticks_ok)}")
    _echo_elapsed_validation(result)
    typer.echo(f"spontaneous_recall={result.summary.spontaneous_recall_events}")
    typer.echo(f"spontaneous_recall_ok={_format_bool(result.spontaneous_recall_ok)}")
    typer.echo(f"required_kinds_ok={_format_bool(result.required_kinds_ok)}")
    for kind_result in result.required_kinds:
        typer.echo(
            f"required_kind={kind_result.kind} "
            f"count={kind_result.count} "
            f"ok={_format_bool(kind_result.ok)}"
        )
    typer.echo(f"forbidden_kinds_ok={_format_bool(result.forbidden_kinds_ok)}")
    for kind_result in result.forbidden_kinds:
        typer.echo(
            f"forbidden_kind={kind_result.kind} "
            f"count={kind_result.count} "
            f"ok={_format_bool(kind_result.ok)}"
        )
    typer.echo(f"min_kind_counts_ok={_format_bool(result.min_kind_counts_ok)}")
    for kind_result in result.min_kind_counts:
        typer.echo(
            f"min_kind_count={kind_result.kind} "
            f"min_count={kind_result.min_count} "
            f"count={kind_result.count} "
            f"ok={_format_bool(kind_result.ok)}"
        )
    _echo_stdout_validation(result)
    typer.echo(f"stderr_checked={_format_bool(result.stderr_checked)}")
    typer.echo(f"stderr_exists={_format_bool(result.stderr_exists)}")
    typer.echo(f"stderr_bytes={result.stderr_bytes}")
    typer.echo(f"stderr_unexpected_lines={result.stderr_unexpected_lines}")
    typer.echo(f"stderr_ok={_format_bool(result.stderr_ok)}")
    typer.echo(f"exit_code_checked={_format_bool(result.exit_code_checked)}")
    typer.echo(f"exit_code_exists={_format_bool(result.exit_code_exists)}")
    typer.echo(f"exit_code={_format_optional_int(result.exit_code)}")
    typer.echo(f"exit_code_ok={_format_bool(result.exit_code_ok)}")
    _echo_preflight_validation(result)
    typer.echo(f"first_timestamp={_format_timestamp(result.summary.first_timestamp)}")
    typer.echo(f"last_timestamp={_format_timestamp(result.summary.last_timestamp)}")
    if not result.ok:
        raise typer.Exit(code=1)


@app.command("validate-profile")
def validate_profile_command(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="検証する観察ログ directory。"),
    ] = Path("observations"),
    profile: Annotated[
        str,
        typer.Option("--profile", help="検証 profile。phase1a-24h / phase1b-24h / phase1c-24h。"),
    ] = "phase1a-24h",
    stderr_path: Annotated[
        Path | None,
        typer.Option("--stderr-path", help="stderr log file。指定時は空であることを検証する。"),
    ] = None,
    stdout_path: Annotated[
        Path | None,
        typer.Option("--stdout-path", help="stdout log file。指定時は必要な文字列を検証する。"),
    ] = None,
    required_stdout_substring: Annotated[
        list[str] | None,
        typer.Option(
            "--require-stdout-substring",
            help="stdout に必要な文字列。複数指定可。",
        ),
    ] = None,
    allowed_stderr_substring: Annotated[
        list[str] | None,
        typer.Option(
            "--allowed-stderr-substring",
            help="stderr に出ても許容する文字列。複数指定可。",
        ),
    ] = None,
    exit_code_path: Annotated[
        Path | None,
        typer.Option(
            "--exit-code-path", help="exit code file。存在する場合は 0 であることを検証する。"
        ),
    ] = None,
    require_exit_code: Annotated[
        bool,
        typer.Option(
            "--require-exit-code/--allow-missing-exit-code",
            help="exit code file の存在を要求する。",
        ),
    ] = False,
    preflight_path: Annotated[
        Path | None,
        typer.Option("--preflight-path", help="preflight log file。指定時は ok=true を検証する。"),
    ] = None,
) -> None:
    try:
        result = validate_profile(
            log_dir=log_dir,
            profile_name=profile,
            stdout_path=stdout_path,
            required_stdout_substrings=tuple(required_stdout_substring or ()),
            stderr_path=stderr_path,
            allowed_stderr_substrings=tuple(allowed_stderr_substring or ()),
            exit_code_path=exit_code_path,
            require_exit_code=require_exit_code,
            preflight_path=preflight_path,
        )
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(f"profile={profile}")
    _echo_run_validation_result(result)
    if not result.ok:
        raise typer.Exit(code=1)


@app.command("validate-phase1-24h")
def validate_phase1_24h_command(
    phase1a_log_dir: Annotated[
        Path,
        typer.Option("--phase1a-log-dir", help="Phase 1a の 24h 観察ログ directory。"),
    ],
    phase1b_log_dir: Annotated[
        Path,
        typer.Option("--phase1b-log-dir", help="Phase 1b の 24h 観察ログ directory。"),
    ],
    phase1c_log_dir: Annotated[
        Path,
        typer.Option("--phase1c-log-dir", help="Phase 1c の 24h 観察ログ directory。"),
    ],
) -> None:
    suite = validate_phase1_24h_suite(
        phase1a_log_dir=phase1a_log_dir,
        phase1b_log_dir=phase1b_log_dir,
        phase1c_log_dir=phase1c_log_dir,
    )
    for item in suite.items:
        _echo_phase1_suite_item(item)
    typer.echo(f"all_ok={_format_bool(suite.ok)}")
    if not suite.ok:
        raise typer.Exit(code=1)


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


@app.command("ablation-smoke")
def ablation_smoke(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="ablation smoke の観察ログ root directory。"),
    ] = Path("observations/ablation-smoke"),
    ticks: Annotated[int, typer.Option("--ticks", min=1, help="各 variant の tick 数。")] = 3,
    tick_seconds: Annotated[
        float,
        typer.Option("--tick-seconds", min=0.001, help="tick 間隔の秒数。"),
    ] = 10.0,
    timestamp: Annotated[
        str | None,
        typer.Option("--timestamp", help="ISO 8601 timestamp。未指定なら現在時刻。"),
    ] = None,
    seed_memory: Annotated[
        str,
        typer.Option("--seed-memory", help="各 variant に共通で入れる seed memory。"),
    ] = "pressure low recovery low valence positive",
    rng_seed: Annotated[
        int,
        typer.Option("--rng-seed", help="各 variant の再現用 seed。"),
    ] = 7,
    structure_subsample: Annotated[
        int,
        typer.Option("--structure-subsample", min=1, help="structure_observer の間引き率。"),
    ] = 1,
) -> None:
    start = _parse_timestamp(timestamp)
    results = run_ablation_suite(
        root_log_dir=log_dir,
        start=start,
        tick_count=ticks,
        tick_seconds=tick_seconds,
        seed_memory=seed_memory,
        rng_seed=rng_seed,
        structure_subsample=structure_subsample,
    )
    for row in compare_ablation_results(results):
        typer.echo(
            f"variant={row.variant_name} "
            f"events_total={row.events_total} "
            f"spontaneous_recall={row.spontaneous_recall_events} "
            f"spontaneous_recall_delta={row.spontaneous_recall_delta} "
            f"recursion_step={row.recursion_step_events} "
            f"recursion_step_delta={row.recursion_step_delta} "
            f"structure_observation={row.structure_observation_events} "
            f"structure_observation_delta={row.structure_observation_delta}"
        )


@app.command("recursion-probe")
def recursion_probe(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="recursion probe の観察ログ directory。"),
    ] = Path("observations/recursion-probe"),
    tick_seconds: Annotated[
        float,
        typer.Option("--tick-seconds", min=0.001, help="probe step 間隔の秒数。"),
    ] = 10.0,
    timestamp: Annotated[
        str | None,
        typer.Option("--timestamp", help="ISO 8601 timestamp。未指定なら現在時刻。"),
    ] = None,
) -> None:
    result = run_recursion_probe(
        log_dir=log_dir,
        start=_parse_timestamp(timestamp),
        tick_seconds=tick_seconds,
    )
    typer.echo(f"events_total={result.event_count}")
    typer.echo(f"quiet={result.quiet_count}")
    typer.echo(f"deepen={result.deepen_count}")
    typer.echo(f"thin={result.thin_count}")


@app.command("structure-probe")
def structure_probe(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="structure probe の観察ログ directory。"),
    ] = Path("observations/structure-probe"),
    timestamp: Annotated[
        str | None,
        typer.Option("--timestamp", help="ISO 8601 timestamp。未指定なら現在時刻。"),
    ] = None,
) -> None:
    result = run_structure_probe(
        log_dir=log_dir,
        timestamp=_parse_timestamp(timestamp),
    )
    typer.echo(f"events_total={result.event_count}")
    typer.echo(f"state_geometry_status={result.state_geometry_status}")
    typer.echo(f"iit_proxy_status={result.iit_proxy_status}")
    typer.echo(f"criticality_proxy_status={result.criticality_proxy_status}")
    typer.echo(f"coupling_gate_status={result.coupling_gate_status}")
    typer.echo(f"recursion_events={result.recursion_events}")


@app.command("report-probe")
def report_probe(
    log_dir: Annotated[
        Path,
        typer.Option("--log-dir", help="report probe の観察ログ directory。"),
    ] = Path("observations/report-probe"),
    timestamp: Annotated[
        str | None,
        typer.Option("--timestamp", help="ISO 8601 timestamp。未指定なら現在時刻。"),
    ] = None,
    response_text: Annotated[
        str,
        typer.Option("--response-text", help="probe 用 report response。"),
    ] = "observable signals stayed within the configured range",
    max_response_chars: Annotated[
        int,
        typer.Option("--max-response-chars", min=1, help="保存する response 文字数上限。"),
    ] = 4000,
    fail: Annotated[
        bool,
        typer.Option("--fail/--no-fail", help="report_error 経路を検証する。"),
    ] = False,
) -> None:
    result = run_report_probe(
        log_dir=log_dir,
        timestamp=_parse_timestamp(timestamp),
        response_text=response_text,
        max_response_chars=max_response_chars,
        fail=fail,
    )
    typer.echo(f"events_total={result.event_count}")
    typer.echo(f"report_event={result.report_event_count}")
    typer.echo(f"report_error={result.report_error_count}")
    typer.echo(f"review_state={result.review_state}")


@app.command("llm-preflight")
def llm_preflight(
    model: Annotated[
        str,
        typer.Option("--model", help="Ollama に導入済みであることを確認する model 名。"),
    ] = DEFAULT_OLLAMA_REPORT_MODEL,
) -> None:
    result = check_ollama_preflight(model=model)
    typer.echo(f"ok={_format_bool(result.ok)}")
    typer.echo(f"server_ok={_format_bool(result.server_ok)}")
    typer.echo(f"model={result.model}")
    typer.echo(f"model_found={_format_bool(result.model_found)}")
    typer.echo(f"installed_models_count={len(result.installed_models)}")
    for installed_model in result.installed_models:
        typer.echo(f"installed_model={installed_model}")
    typer.echo(f"error_type={result.error_type or ''}")
    if not result.ok:
        raise typer.Exit(code=1)


def _run_real_time(runtime: YumeoriRuntime, ticks: int, tick_seconds: float) -> RuntimeResult:
    start_wall_time = datetime.now(UTC)
    start_monotonic = time.monotonic()
    latest = runtime.run_once(start_wall_time)
    events = list(latest.events)
    for tick_index in range(1, ticks):
        target_monotonic = start_monotonic + tick_seconds * tick_index
        _sleep_until_monotonic(target_monotonic)
        elapsed_seconds = time.monotonic() - start_monotonic
        now = start_wall_time + timedelta(seconds=elapsed_seconds)
        latest = runtime.run_once(now)
        events.extend(latest.events)
    return RuntimeResult(events=events, review_state=latest.review_state)


def _sleep_until_monotonic(target_monotonic: float) -> None:
    while True:
        remaining_seconds = target_monotonic - time.monotonic()
        if remaining_seconds <= 0:
            return
        time.sleep(remaining_seconds)


def _parse_timestamp(value: str | None) -> datetime:
    if value is None:
        return datetime.now(UTC)
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def _parse_embedding_backend(value: str) -> EmbeddingBackend:
    if value == "toy" or value == "sentence-transformer":
        return value
    msg = "embedding-backend must be toy or sentence-transformer"
    raise typer.BadParameter(msg)


def _parse_report_backend(value: str) -> ReportBackend:
    if value == "null" or value == "ollama":
        return value
    msg = "report-layer must be null or ollama"
    raise typer.BadParameter(msg)


def _parse_kind_count_requirement(value: str) -> tuple[str, int]:
    kind, separator, raw_count = value.partition("=")
    if separator == "" or not kind:
        msg = "min-kind-count must use kind=count"
        raise typer.BadParameter(msg)
    try:
        min_count = int(raw_count)
    except ValueError as exc:
        msg = "min-kind-count count must be an integer"
        raise typer.BadParameter(msg) from exc
    if min_count <= 0:
        msg = "min-kind-count count must be positive"
        raise typer.BadParameter(msg)
    return kind, min_count


def _echo_run_validation_result(result: RunValidationResult) -> None:
    typer.echo(f"ok={_format_bool(result.ok)}")
    typer.echo(f"ticks={result.summary.tick_events}")
    typer.echo(f"expected_ticks={result.expected_ticks}")
    typer.echo(f"ticks_ok={_format_bool(result.ticks_ok)}")
    _echo_elapsed_validation(result)
    typer.echo(f"spontaneous_recall={result.summary.spontaneous_recall_events}")
    typer.echo(f"spontaneous_recall_ok={_format_bool(result.spontaneous_recall_ok)}")
    typer.echo(f"required_kinds_ok={_format_bool(result.required_kinds_ok)}")
    for kind_result in result.required_kinds:
        typer.echo(
            f"required_kind={kind_result.kind} "
            f"count={kind_result.count} "
            f"ok={_format_bool(kind_result.ok)}"
        )
    typer.echo(f"forbidden_kinds_ok={_format_bool(result.forbidden_kinds_ok)}")
    for kind_result in result.forbidden_kinds:
        typer.echo(
            f"forbidden_kind={kind_result.kind} "
            f"count={kind_result.count} "
            f"ok={_format_bool(kind_result.ok)}"
        )
    typer.echo(f"min_kind_counts_ok={_format_bool(result.min_kind_counts_ok)}")
    for kind_result in result.min_kind_counts:
        typer.echo(
            f"min_kind_count={kind_result.kind} "
            f"min_count={kind_result.min_count} "
            f"count={kind_result.count} "
            f"ok={_format_bool(kind_result.ok)}"
        )
    _echo_stdout_validation(result)
    typer.echo(f"stderr_checked={_format_bool(result.stderr_checked)}")
    typer.echo(f"stderr_exists={_format_bool(result.stderr_exists)}")
    typer.echo(f"stderr_bytes={result.stderr_bytes}")
    typer.echo(f"stderr_unexpected_lines={result.stderr_unexpected_lines}")
    typer.echo(f"stderr_ok={_format_bool(result.stderr_ok)}")
    typer.echo(f"exit_code_checked={_format_bool(result.exit_code_checked)}")
    typer.echo(f"exit_code_exists={_format_bool(result.exit_code_exists)}")
    typer.echo(f"exit_code={_format_optional_int(result.exit_code)}")
    typer.echo(f"exit_code_ok={_format_bool(result.exit_code_ok)}")
    _echo_preflight_validation(result)
    typer.echo(f"first_timestamp={_format_timestamp(result.summary.first_timestamp)}")
    typer.echo(f"last_timestamp={_format_timestamp(result.summary.last_timestamp)}")


def _echo_elapsed_validation(result: RunValidationResult) -> None:
    typer.echo(f"elapsed_checked={_format_bool(result.elapsed.checked)}")
    typer.echo(f"elapsed_seconds={_format_optional_float(result.elapsed.elapsed_seconds)}")
    typer.echo(f"min_elapsed_seconds={_format_optional_float(result.elapsed.min_seconds)}")
    typer.echo(f"elapsed_ok={_format_bool(result.elapsed.ok)}")


def _echo_stdout_validation(result: RunValidationResult) -> None:
    typer.echo(f"stdout_checked={_format_bool(result.stdout.checked)}")
    typer.echo(f"stdout_exists={_format_bool(result.stdout.exists)}")
    typer.echo(f"stdout_bytes={result.stdout.byte_count}")
    typer.echo(f"stdout_ok={_format_bool(result.stdout.ok)}")
    typer.echo(f"stdout_missing_substrings={len(result.stdout.missing_substrings)}")
    for missing in result.stdout.missing_substrings:
        typer.echo(f"stdout_missing_substring={missing}")


def _echo_preflight_validation(result: RunValidationResult) -> None:
    typer.echo(f"preflight_checked={_format_bool(result.preflight.checked)}")
    typer.echo(f"preflight_exists={_format_bool(result.preflight.exists)}")
    typer.echo(f"preflight_ok_value={_format_bool(result.preflight.ok_value)}")
    typer.echo(f"preflight_server_ok={_format_bool(result.preflight.server_ok)}")
    typer.echo(f"preflight_model_found={_format_bool(result.preflight.model_found)}")
    typer.echo(f"preflight_expected_model={result.preflight.expected_model or ''}")
    typer.echo(f"preflight_model={result.preflight.model or ''}")
    typer.echo(f"preflight_model_ok={_format_bool(result.preflight.model_ok)}")
    typer.echo(f"preflight_ok={_format_bool(result.preflight.ok)}")


def _echo_phase1_suite_item(item: RunProfileSuiteItem) -> None:
    result = item.result
    typer.echo(
        f"phase={item.phase} "
        f"profile={item.profile_name} "
        f"ok={_format_bool(result.ok)} "
        f"ticks={result.summary.tick_events} "
        f"expected_ticks={result.expected_ticks} "
        f"ticks_ok={_format_bool(result.ticks_ok)} "
        f"elapsed_ok={_format_bool(result.elapsed.ok)} "
        f"spontaneous_recall={result.summary.spontaneous_recall_events} "
        f"spontaneous_recall_ok={_format_bool(result.spontaneous_recall_ok)} "
        f"stdout_ok={_format_bool(result.stdout.ok)} "
        f"stderr_ok={_format_bool(result.stderr_ok)} "
        f"exit_code_ok={_format_bool(result.exit_code_ok)} "
        f"forbidden_kinds_ok={_format_bool(result.forbidden_kinds_ok)} "
        f"min_kind_counts_ok={_format_bool(result.min_kind_counts_ok)} "
        f"preflight_ok={_format_bool(result.preflight.ok)} "
        f"log_dir={item.log_dir}"
    )


def _format_timestamp(value: datetime | None) -> str:
    if value is None:
        return ""
    return value.isoformat()


def _format_bool(value: bool) -> str:
    return "true" if value else "false"


def _format_optional_int(value: int | None) -> str:
    if value is None:
        return ""
    return str(value)


def _format_optional_float(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.3f}"
