from __future__ import annotations

import importlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeAlias, cast

ListFunction: TypeAlias = Callable[[], object]


class OllamaListClient(Protocol):
    def list(self) -> object: ...


@dataclass(frozen=True, slots=True)
class OllamaPreflightResult:
    model: str
    server_ok: bool
    model_found: bool
    installed_models: tuple[str, ...]
    error_type: str | None = None

    @property
    def ok(self) -> bool:
        return self.server_ok and self.model_found


class OllamaModuleListClient:
    def __init__(self) -> None:
        try:
            module = importlib.import_module("ollama")
        except ModuleNotFoundError as exc:
            msg = "ollama package is required; install yumeori with the llm extra"
            raise RuntimeError(msg) from exc
        candidate = vars(module).get("list")
        if not callable(candidate):
            msg = "ollama.list is not callable"
            raise RuntimeError(msg)
        self._list: ListFunction = candidate

    def list(self) -> object:
        return self._list()


def check_ollama_preflight(
    *,
    model: str,
    client: OllamaListClient | None = None,
) -> OllamaPreflightResult:
    try:
        active_client = client or OllamaModuleListClient()
        response = active_client.list()
        installed_models = _extract_model_names(response)
    except Exception as exc:
        return OllamaPreflightResult(
            model=model,
            server_ok=False,
            model_found=False,
            installed_models=(),
            error_type=type(exc).__name__,
        )
    return OllamaPreflightResult(
        model=model,
        server_ok=True,
        model_found=model in installed_models,
        installed_models=installed_models,
        error_type=None,
    )


def _extract_model_names(response: object) -> tuple[str, ...]:
    models_value = _read_value(response, "models")
    if not isinstance(models_value, Sequence) or isinstance(models_value, str | bytes):
        return ()

    models_sequence = cast(Sequence[object], models_value)
    names: list[str] = []
    for model_value in models_sequence:
        name = _read_value(model_value, "model")
        if isinstance(name, str):
            names.append(name)
    return tuple(names)


def _read_value(source: object, key: str) -> object:
    if isinstance(source, Mapping):
        mapping = cast(Mapping[object, object], source)
        return mapping.get(key)
    return getattr(source, key, None)
