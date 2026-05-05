from __future__ import annotations

from typing import Protocol

from yumeori.models import Event


class ReportLayer(Protocol):
    def report(self, state: object, prompt: str | None = None) -> Event | None: ...


class NullReportLayer:
    def report(self, state: object, prompt: str | None = None) -> Event | None:
        return None
