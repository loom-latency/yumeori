from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from yumeori.models import ClaimLevel, Event, EventSource, EvidenceLevel, JsonValue, RiskLevel


def make_event(
    *,
    source: EventSource,
    kind: str,
    timestamp: datetime | None = None,
    event_id: UUID | None = None,
    parent_event_ids: list[UUID] | None = None,
    evidence_level: EvidenceLevel = "low",
    claim_level: ClaimLevel = "instrument",
    risk_level: RiskLevel = "nominal",
    probe_id: UUID | None = None,
    notes: str = "",
    payload: dict[str, JsonValue] | None = None,
) -> Event:
    return Event(
        event_id=event_id or uuid4(),
        parent_event_ids=parent_event_ids or [],
        timestamp=timestamp or datetime.now(UTC),
        source=source,
        kind=kind,
        evidence_level=evidence_level,
        claim_level=claim_level,
        risk_level=risk_level,
        probe_id=probe_id,
        notes=notes,
        payload=payload or {},
    )
