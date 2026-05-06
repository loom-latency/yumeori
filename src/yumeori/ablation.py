from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from yumeori.log_summary import LogSummary, summarize_log
from yumeori.runtime_factory import RuntimeFactoryConfig, build_runtime


@dataclass(frozen=True, slots=True)
class AblationVariant:
    name: str
    spontaneous_rate: float
    enable_recursion_layer: bool
    enable_structure_observer: bool


@dataclass(frozen=True, slots=True)
class AblationResult:
    variant: AblationVariant
    log_dir: Path
    summary: LogSummary


@dataclass(frozen=True, slots=True)
class AblationComparisonRow:
    variant_name: str
    events_total: int
    spontaneous_recall_events: int
    recursion_step_events: int
    structure_observation_events: int
    spontaneous_recall_delta: int
    recursion_step_delta: int
    structure_observation_delta: int


DEFAULT_VARIANTS: tuple[AblationVariant, ...] = (
    AblationVariant(
        name="full_toy",
        spontaneous_rate=1.0,
        enable_recursion_layer=True,
        enable_structure_observer=True,
    ),
    AblationVariant(
        name="no_spontaneous_recall",
        spontaneous_rate=0.0,
        enable_recursion_layer=True,
        enable_structure_observer=True,
    ),
    AblationVariant(
        name="no_recursion_layer",
        spontaneous_rate=1.0,
        enable_recursion_layer=False,
        enable_structure_observer=True,
    ),
    AblationVariant(
        name="no_structure_observer",
        spontaneous_rate=1.0,
        enable_recursion_layer=True,
        enable_structure_observer=False,
    ),
)


def run_ablation_suite(
    *,
    root_log_dir: Path | str,
    start: datetime,
    tick_count: int,
    tick_seconds: float,
    seed_memory: str,
    rng_seed: int,
    structure_subsample: int,
    variants: tuple[AblationVariant, ...] = DEFAULT_VARIANTS,
) -> list[AblationResult]:
    results: list[AblationResult] = []
    root_path = Path(root_log_dir)
    for variant in variants:
        log_dir = root_path / variant.name
        runtime = build_runtime(
            RuntimeFactoryConfig(
                log_dir=log_dir,
                now=start,
                seed_memory=seed_memory,
                rng_seed=rng_seed,
                spontaneous_rate=variant.spontaneous_rate,
                enable_recursion_layer=variant.enable_recursion_layer,
                enable_structure_observer=variant.enable_structure_observer,
                structure_subsample=structure_subsample,
            )
        )
        runtime.run_ticks(start=start, tick_count=tick_count, tick_seconds=tick_seconds)
        results.append(
            AblationResult(
                variant=variant,
                log_dir=log_dir,
                summary=summarize_log(log_dir),
            )
        )
    return results


def compare_ablation_results(
    results: list[AblationResult],
    reference_name: str = "full_toy",
) -> list[AblationComparisonRow]:
    reference = _find_reference(results, reference_name)
    rows: list[AblationComparisonRow] = []
    for result in results:
        rows.append(
            AblationComparisonRow(
                variant_name=result.variant.name,
                events_total=result.summary.total_events,
                spontaneous_recall_events=result.summary.spontaneous_recall_events,
                recursion_step_events=result.summary.recursion_step_events,
                structure_observation_events=result.summary.structure_observation_events,
                spontaneous_recall_delta=(
                    result.summary.spontaneous_recall_events
                    - reference.summary.spontaneous_recall_events
                ),
                recursion_step_delta=(
                    result.summary.recursion_step_events - reference.summary.recursion_step_events
                ),
                structure_observation_delta=(
                    result.summary.structure_observation_events
                    - reference.summary.structure_observation_events
                ),
            )
        )
    return rows


def _find_reference(results: list[AblationResult], reference_name: str) -> AblationResult:
    for result in results:
        if result.variant.name == reference_name:
            return result
    msg = f"reference ablation variant was not found: {reference_name}"
    raise ValueError(msg)
