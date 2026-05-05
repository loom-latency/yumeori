from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from yumeori.events import make_event
from yumeori.models import Event


def test_未知フィールドを渡したら拒否する() -> None:
    data: dict[str, object] = {
        "event_id": str(uuid4()),
        "parent_event_ids": list[str](),
        "timestamp": "2026-01-01T00:00:00Z",
        "source": "substrate",
        "kind": "tick",
        "unexpected": "no",
    }

    with pytest.raises(ValidationError):
        Event.model_validate_json(json.dumps(data))


def test_claim_levelを省略したらinstrumentになる() -> None:
    event = make_event(
        source="substrate",
        kind="tick",
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
    )

    assert event.claim_level == "instrument"


def test_jsonl一行を検証して再出力できる() -> None:
    event_id = uuid4()
    line = json.dumps(
        {
            "event_id": str(event_id),
            "parent_event_ids": [],
            "timestamp": "2026-01-01T00:00:00Z",
            "source": "memory",
            "kind": "spontaneous_recall",
            "evidence_level": "low",
            "claim_level": "instrument",
            "risk_level": "nominal",
            "probe_id": None,
            "notes": "",
            "payload": {"entry_id": "abc"},
        }
    )

    event = Event.model_validate_json(line)
    dumped = Event.model_validate_json(event.model_dump_json())

    assert dumped.event_id == event_id
