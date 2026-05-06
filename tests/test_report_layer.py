from __future__ import annotations

import importlib
from datetime import UTC, datetime
from types import ModuleType

import pytest

from yumeori.models import JsonValue
from yumeori.report_layer import (
    NullReportLayer,
    OllamaModuleClient,
    OllamaReportConfig,
    OllamaReportLayer,
)


class FakeOllamaClient:
    def __init__(self, response_text: str) -> None:
        self.response_text = response_text
        self.model = ""
        self.messages: list[dict[str, str]] = []
        self.options: dict[str, JsonValue] = {}

    def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        options: dict[str, JsonValue],
    ) -> object:
        self.model = model
        self.messages = messages
        self.options = options
        return {"message": {"content": self.response_text}}


class InvalidOllamaClient:
    def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        options: dict[str, JsonValue],
    ) -> object:
        return {"message": {"content": None}}


def test_NullReportLayerはeventを作らない() -> None:
    layer = NullReportLayer()

    event = layer.report(state={"tick": 1})

    assert event is None


def test_OllamaReportLayerはreport_trace_id必須のeventを作る() -> None:
    client = FakeOllamaClient("observable signals stayed within the configured range")
    now = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    layer = OllamaReportLayer(
        client=client,
        config=OllamaReportConfig(model="local-test", temperature=0.0, num_predict=64),
        clock=lambda: now,
    )

    event = layer.report(state={"tick": 1})

    assert event.source == "report"
    assert event.kind == "report_event"
    assert event.timestamp == now
    assert event.evidence_level == "low"
    assert event.claim_level == "instrument"
    assert isinstance(event.payload["report_trace_id"], str)
    assert client.model == "local-test"
    assert event.payload["response_text"] == "observable signals stayed within the configured range"
    assert event.payload["response_truncated"] is False


def test_OllamaReportLayerはprompt本文をpayloadに保存しない() -> None:
    client = FakeOllamaClient("short report")
    layer = OllamaReportLayer(client=client, config=OllamaReportConfig(model="local-test"))

    event = layer.report(state={}, prompt="private runtime detail")

    assert "private runtime detail" not in event.payload.values()
    assert client.messages[0]["content"].endswith("private runtime detail")


def test_OllamaReportLayerはmessage_contentが無いresponseを拒否する() -> None:
    layer = OllamaReportLayer(client=InvalidOllamaClient())

    with pytest.raises(RuntimeError):
        layer.report(state={})


def test_OllamaReportLayerは長いresponseを切り詰める() -> None:
    client = FakeOllamaClient("abcdef")
    layer = OllamaReportLayer(
        client=client,
        config=OllamaReportConfig(model="local-test", max_response_chars=3),
    )

    event = layer.report(state={})

    assert event.payload["response_length"] == 6
    assert event.payload["response_text"] == "abc"
    assert event.payload["response_truncated"] is True


def test_OllamaModuleClientはollama_chatを呼び出せる(monkeypatch: pytest.MonkeyPatch) -> None:
    module = ModuleType("ollama")
    calls: list[str] = []

    def fake_chat(
        *,
        model: str,
        messages: list[dict[str, str]],
        options: dict[str, JsonValue],
    ) -> object:
        calls.append(model)
        return {"message": {"content": messages[0]["content"]}}

    module.__dict__["chat"] = fake_chat

    def fake_import_module(name: str) -> ModuleType:
        return module

    monkeypatch.setattr(importlib, "import_module", fake_import_module)
    client = OllamaModuleClient()

    response = client.chat(
        model="local-test",
        messages=[{"role": "user", "content": "hello"}],
        options={"temperature": 0.0},
    )

    assert response == {"message": {"content": "hello"}}
    assert calls == ["local-test"]


def test_OllamaModuleClientはollama未導入なら説明付きで拒否する(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_import_module(name: str) -> ModuleType:
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(importlib, "import_module", fake_import_module)

    with pytest.raises(RuntimeError, match="llm extra"):
        OllamaModuleClient()
