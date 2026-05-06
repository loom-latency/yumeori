from __future__ import annotations

from dataclasses import dataclass

from yumeori.ollama_preflight import check_ollama_preflight


@dataclass(frozen=True, slots=True)
class _ModelRecord:
    model: str


@dataclass(frozen=True, slots=True)
class _ListResponse:
    models: tuple[object, ...]


class _StaticListClient:
    def __init__(self, response: object) -> None:
        self._response = response

    def list(self) -> object:
        return self._response


class _FailingListClient:
    def list(self) -> object:
        raise ConnectionError("server unavailable")


def test_check_ollama_preflightはmodelがあるとokになる() -> None:
    response = _ListResponse(models=(_ModelRecord("phi3:mini"),))

    result = check_ollama_preflight(
        model="phi3:mini",
        client=_StaticListClient(response),
    )

    assert result.ok is True
    assert result.server_ok is True
    assert result.model_found is True
    assert result.installed_models == ("phi3:mini",)
    assert result.error_type is None


def test_check_ollama_preflightはmodelが無いとngになる() -> None:
    response = {"models": [{"model": "llama3.2:latest"}]}

    result = check_ollama_preflight(
        model="phi3:mini",
        client=_StaticListClient(response),
    )

    assert result.ok is False
    assert result.server_ok is True
    assert result.model_found is False
    assert result.installed_models == ("llama3.2:latest",)
    assert result.error_type is None


def test_check_ollama_preflightは接続失敗時にngになる() -> None:
    result = check_ollama_preflight(
        model="phi3:mini",
        client=_FailingListClient(),
    )

    assert result.ok is False
    assert result.server_ok is False
    assert result.model_found is False
    assert result.installed_models == ()
    assert result.error_type == "ConnectionError"
