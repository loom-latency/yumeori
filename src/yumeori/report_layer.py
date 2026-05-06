from __future__ import annotations

import importlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol, TypeAlias, cast
from uuid import uuid4

from yumeori.events import make_event
from yumeori.models import Event, JsonValue

ChatFunction: TypeAlias = Callable[..., object]


class ReportLayer(Protocol):
    def report(self, state: object, prompt: str | None = None) -> Event | None: ...


class NullReportLayer:
    def report(self, state: object, prompt: str | None = None) -> Event | None:
        return None


class OllamaChatClient(Protocol):
    def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        options: dict[str, JsonValue],
    ) -> object: ...


@dataclass(frozen=True, slots=True)
class OllamaReportConfig:
    model: str = "phi3:mini"
    temperature: float = 0.0
    num_predict: int = 256
    max_prompt_chars: int = 4000
    max_response_chars: int = 4000


class OllamaModuleClient:
    def __init__(self) -> None:
        try:
            module = importlib.import_module("ollama")
        except ModuleNotFoundError as exc:
            msg = "ollama package is required; install yumeori with the llm extra"
            raise RuntimeError(msg) from exc
        candidate = vars(module).get("chat")
        if not callable(candidate):
            msg = "ollama.chat is not callable"
            raise RuntimeError(msg)
        self._chat: ChatFunction = candidate

    def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        options: dict[str, JsonValue],
    ) -> object:
        return self._chat(model=model, messages=messages, options=options)


class OllamaReportLayer:
    def __init__(
        self,
        client: OllamaChatClient | None = None,
        config: OllamaReportConfig | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._client = client or OllamaModuleClient()
        self._config = config or OllamaReportConfig()
        self._clock = clock or (lambda: datetime.now(UTC))

    def report(self, state: object, prompt: str | None = None) -> Event:
        report_trace_id = str(uuid4())
        prompt_text = _build_prompt(state, prompt, self._config.max_prompt_chars)
        response = self._client.chat(
            model=self._config.model,
            messages=[{"role": "user", "content": prompt_text}],
            options={
                "temperature": self._config.temperature,
                "num_predict": self._config.num_predict,
            },
        )
        response_text = _extract_response_text(response)
        stored_response_text, response_truncated = _clip_text(
            response_text,
            self._config.max_response_chars,
        )
        return make_event(
            source="report",
            kind="report_event",
            timestamp=self._clock(),
            evidence_level="low",
            claim_level="instrument",
            risk_level="nominal",
            payload={
                "report_trace_id": report_trace_id,
                "prompt_length": len(prompt_text),
                "response_length": len(response_text),
                "response_text": stored_response_text,
                "response_truncated": response_truncated,
            },
        )


def _build_prompt(state: object, prompt: str | None, max_chars: int) -> str:
    source_text = prompt if prompt is not None else str(state)
    clipped, _truncated = _clip_text(source_text, max_chars)
    return (
        "Write a neutral observation report about the provided runtime state. "
        "Do not make a sentience or consciousness claim. "
        "Keep the report about observable signals only.\n\n"
        f"Runtime state:\n{clipped}"
    )


def _extract_response_text(response: object) -> str:
    message = getattr(response, "message", None)
    content = getattr(message, "content", None)
    if isinstance(content, str):
        return content

    if isinstance(response, Mapping):
        response_mapping = cast(Mapping[object, object], response)
        message_value = response_mapping.get("message")
        if isinstance(message_value, Mapping):
            message_mapping = cast(Mapping[object, object], message_value)
            content_value = message_mapping.get("content")
            if isinstance(content_value, str):
                return content_value

    msg = "ollama response did not include message content"
    raise RuntimeError(msg)


def _clip_text(value: str, max_chars: int) -> tuple[str, bool]:
    if max_chars <= 0:
        msg = "max_chars must be positive"
        raise ValueError(msg)
    if len(value) <= max_chars:
        return value, False
    return value[:max_chars], True
