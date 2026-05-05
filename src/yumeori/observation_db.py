from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import cast

import duckdb


@dataclass(frozen=True, slots=True)
class ObservationDbRefresh:
    database_path: Path
    source_file_count: int
    event_count: int


class DuckDbObservationView:
    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path)

    def refresh_from_jsonl(self, log_dir: Path | str) -> ObservationDbRefresh:
        source_files = _jsonl_files(log_dir)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = duckdb.connect(str(self.database_path))
        try:
            connection.execute("DROP TABLE IF EXISTS events")
            connection.execute(
                """
                CREATE TABLE events AS
                SELECT
                    CAST(event_id AS VARCHAR) AS event_id,
                    timestamp,
                    CAST(source AS VARCHAR) AS source,
                    CAST(kind AS VARCHAR) AS kind,
                    CAST(evidence_level AS VARCHAR) AS evidence_level,
                    CAST(claim_level AS VARCHAR) AS claim_level,
                    CAST(risk_level AS VARCHAR) AS risk_level
                FROM read_json(?, format='newline_delimited')
                """,
                [[str(path) for path in source_files]],
            )
            event_count = _fetch_int(connection, "SELECT COUNT(*) FROM events")
        finally:
            connection.close()
        return ObservationDbRefresh(
            database_path=self.database_path,
            source_file_count=len(source_files),
            event_count=event_count,
        )

    def count_events(self, kind: str | None = None) -> int:
        connection = duckdb.connect(str(self.database_path))
        try:
            if kind is None:
                return _fetch_int(connection, "SELECT COUNT(*) FROM events")
            return _fetch_int(connection, "SELECT COUNT(*) FROM events WHERE kind = ?", [kind])
        finally:
            connection.close()

    def count_by_kind(self) -> dict[str, int]:
        connection = duckdb.connect(str(self.database_path))
        try:
            rows = cast(
                list[tuple[object, ...]],
                connection.execute(
                    "SELECT kind, COUNT(*) FROM events GROUP BY kind ORDER BY kind"
                ).fetchall(),
            )
        finally:
            connection.close()

        counts: dict[str, int] = {}
        for row in rows:
            kind = row[0]
            if isinstance(kind, str):
                counts[kind] = _to_int(row[1])
        return counts


def _jsonl_files(log_dir: Path | str) -> tuple[Path, ...]:
    path = Path(log_dir)
    files = tuple(sorted(path.glob("*.jsonl")))
    if files:
        return files
    msg = f"JSONL log files were not found: {path}"
    raise FileNotFoundError(msg)


def _fetch_int(
    connection: duckdb.DuckDBPyConnection,
    query: str,
    parameters: list[object] | None = None,
) -> int:
    row = cast(tuple[object, ...] | None, connection.execute(query, parameters).fetchone())
    if row is None:
        return 0
    return _to_int(row[0])


def _to_int(value: object) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        return int(value)
    msg = f"integer value was expected: {type(value).__name__}"
    raise TypeError(msg)
