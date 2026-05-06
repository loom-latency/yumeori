from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from yumeori.embeddings import ToyEmbedding
from yumeori.ethics_control import EthicsControl
from yumeori.indexes import NumpyLinearSearch
from yumeori.memory_store import MemoryStore, MemoryStoreConfig
from yumeori.models import SubstrateState
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.recursion_layer import RecursionLayer
from yumeori.runtime import YumeoriRuntime
from yumeori.structure_observer import StructureObserver, StructureObserverConfig
from yumeori.substrate_loop import SimpleSubstrateLoop


@dataclass(frozen=True, slots=True)
class RuntimeFactoryConfig:
    log_dir: Path
    now: datetime
    seed_memory: str | None = None
    rng_seed: int | None = None
    spontaneous_rate: float = 0.01
    enable_recursion_layer: bool = False
    enable_structure_observer: bool = False
    structure_subsample: int = 100


def build_runtime(config: RuntimeFactoryConfig) -> YumeoriRuntime:
    embedding = ToyEmbedding()
    index = NumpyLinearSearch(embedding.dim)
    rng = random.Random(config.rng_seed) if config.rng_seed is not None else None
    memory_store = MemoryStore(
        embedding=embedding,
        index=index,
        config=MemoryStoreConfig(spontaneous_rate=config.spontaneous_rate),
        rng=rng,
    )
    if config.seed_memory is not None and config.seed_memory.strip():
        memory_store.write(config.seed_memory.strip(), _seed_state(), config.now)
    return YumeoriRuntime(
        substrate_loop=SimpleSubstrateLoop(memory_store),
        logger=JsonlObservationLogger(config.log_dir),
        ethics_control=EthicsControl(),
        recursion_layer=RecursionLayer() if config.enable_recursion_layer else None,
        structure_observer=(
            StructureObserver(StructureObserverConfig(subsample_rate=config.structure_subsample))
            if config.enable_structure_observer
            else None
        ),
    )


def _seed_state() -> SubstrateState:
    return SubstrateState(
        maintenance_pressure=0.0,
        recovery_need=0.0,
        valence_proxy=0.0,
        arousal_proxy=0.2,
        instability_index=0.0,
    )
