from __future__ import annotations

from datetime import datetime
from typing import Literal, TypeAlias
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

JsonValue: TypeAlias = str | int | float | bool | None

EvidenceLevel: TypeAlias = Literal["low", "medium", "high"]
ClaimLevel: TypeAlias = Literal["instrument", "candidate_marker", "review_required"]
RiskLevel: TypeAlias = Literal["nominal", "elevated", "warning"]
RunState: TypeAlias = Literal["active", "review_required", "inactive", "archive"]
EventSource: TypeAlias = Literal[
    "substrate",
    "memory",
    "structure",
    "recursion",
    "report",
    "external",
    "ethics",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class SubstrateState(StrictModel):
    maintenance_pressure: float = Field(ge=0.0, le=1.0)
    recovery_need: float = Field(ge=0.0, le=1.0)
    valence_proxy: float = Field(ge=-1.0, le=1.0)
    arousal_proxy: float = Field(ge=0.0, le=1.0)
    instability_index: float = Field(ge=0.0, le=1.0)


class MemoryEntry(StrictModel):
    entry_id: UUID
    encoded_at: datetime
    content: str = Field(min_length=1)
    valence_proxy_at_encode: float = Field(ge=-1.0, le=1.0)
    arousal_proxy_at_encode: float = Field(ge=0.0, le=1.0)
    retrieval_count: int = Field(ge=0)
    last_retrieved_at: datetime | None
    origin_event_id: UUID
    decay_weight: float = Field(ge=0.0, le=1.0, default=1.0)


class Event(StrictModel):
    event_id: UUID
    parent_event_ids: list[UUID] = Field(default_factory=list[UUID])
    timestamp: datetime
    source: EventSource
    kind: str = Field(min_length=1)
    evidence_level: EvidenceLevel = "low"
    claim_level: ClaimLevel = "instrument"
    risk_level: RiskLevel = "nominal"
    probe_id: UUID | None = None
    notes: str = ""
    payload: dict[str, JsonValue] = Field(default_factory=dict)

    @field_validator("timestamp")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            msg = "timestamp must include timezone"
            raise ValueError(msg)
        return value
