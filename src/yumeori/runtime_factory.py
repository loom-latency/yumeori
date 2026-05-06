from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from yumeori.embeddings import SentenceTransformerEmbedding, ToyEmbedding
from yumeori.ethics_control import EthicsControl
from yumeori.indexes import FaissIndex, NumpyLinearSearch
from yumeori.memory_store import EmbeddingProvider, MemoryStore, MemoryStoreConfig, VectorIndex
from yumeori.models import SubstrateState
from yumeori.observation_logger import JsonlObservationLogger
from yumeori.recursion_layer import RecursionLayer
from yumeori.report_layer import OllamaReportConfig, OllamaReportLayer, ReportLayer
from yumeori.runtime import YumeoriRuntime
from yumeori.structure_observer import StructureObserver, StructureObserverConfig
from yumeori.substrate_loop import SimpleSubstrateLoop

EmbeddingBackend = Literal["toy", "sentence-transformer"]
ReportBackend = Literal["null", "ollama"]
DEFAULT_SENTENCE_TRANSFORMER_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_OLLAMA_REPORT_MODEL = "phi3:mini"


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
    embedding_backend: EmbeddingBackend = "toy"
    embedding_model: str = DEFAULT_SENTENCE_TRANSFORMER_MODEL
    embedding_device: str | None = None
    report_backend: ReportBackend = "null"
    report_model: str = DEFAULT_OLLAMA_REPORT_MODEL
    report_interval_ticks: int = 1000
    report_num_predict: int = 256


def build_runtime(config: RuntimeFactoryConfig) -> YumeoriRuntime:
    embedding, index = _build_memory_components(config)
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
        report_layer=_build_report_layer(config),
        report_interval_ticks=config.report_interval_ticks,
    )


def _build_memory_components(
    config: RuntimeFactoryConfig,
) -> tuple[EmbeddingProvider, VectorIndex]:
    if config.embedding_backend == "toy":
        embedding = ToyEmbedding()
        return embedding, NumpyLinearSearch(embedding.dim)

    embedding = SentenceTransformerEmbedding(
        model_name_or_path=config.embedding_model,
        device=config.embedding_device,
    )
    return embedding, FaissIndex(embedding.dim)


def _build_report_layer(config: RuntimeFactoryConfig) -> ReportLayer | None:
    if config.report_backend == "null":
        return None

    return OllamaReportLayer(
        config=OllamaReportConfig(
            model=config.report_model,
            num_predict=config.report_num_predict,
        )
    )


def _seed_state() -> SubstrateState:
    return SubstrateState(
        maintenance_pressure=0.0,
        recovery_need=0.0,
        valence_proxy=0.0,
        arousal_proxy=0.2,
        instability_index=0.0,
    )
