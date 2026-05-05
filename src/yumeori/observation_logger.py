from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from yumeori.models import Event


class JsonlObservationLogger:
    def __init__(self, log_dir: Path | str) -> None:
        self.log_dir = Path(log_dir)

    def append(self, event: Event) -> Path:
        path = self.path_for(event.timestamp)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(event.model_dump_json())
            handle.write("\n")
        return path

    def flush(self) -> None:
        return None

    def read_all(self) -> Iterator[Event]:
        for path in sorted(self.log_dir.glob("*.jsonl")):
            with path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    stripped = line.strip()
                    if stripped:
                        yield Event.model_validate_json(stripped)

    def path_for(self, timestamp: datetime) -> Path:
        month = timestamp.astimezone(UTC).strftime("%Y-%m")
        return self.log_dir / f"{month}.jsonl"
