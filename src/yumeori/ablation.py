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
