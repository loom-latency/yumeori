# 観察ログ schema

Yumeori は runtime behavior を append-only JSONL として記録する。JSONL を記録の正本とし、DuckDB は query view として使う。

## 保存形式

- format: JSONL、1 event per line。
- rotation: monthly files。
- query layer: DuckDB over JSONL。
- raw logs: 原則非公開。
- derived summaries: 公開可否を別途 review する。

## Event Envelope

各 event は共通 envelope を持つ。

```json
{
  "event_id": "uuid",
  "parent_event_ids": [],
  "timestamp": "2026-01-01T00:00:00Z",
  "source": "substrate",
  "kind": "tick",
  "evidence_level": "low",
  "claim_level": "instrument",
  "risk_level": "nominal",
  "probe_id": null,
  "notes": "",
  "payload": {
    "tick_count": 1
  }
}
```

## Sources

| Source | 意味 |
|---|---|
| `substrate` | tick loop and maintenance-state update。 |
| `memory` | memory write, decay, retrieval, spontaneous recall。 |
| `structure` | passive structural observation。 |
| `recursion` | recursion-mode update。 |
| `report` | external language report。 |
| `external` | explicit external input or configuration event。 |
| `ethics` | review, pause, archive, claim-boundary event。 |

## Event Kinds

現在の runtime が出力する主要 event kind:

- `tick`
- `memory_decay`
- `spontaneous_recall`
- `structure_observation`
- `recursion_step`
- `report_event`
- `report_error`
- `review_state_change`

運用上予約されている event kind:

- `archive`

## Payload Fields

Events include a `payload` object. `payload` fields depend on `kind`; unused fields are omitted.

Typical payload fields:

| Event kind | 主な payload |
|---|---|
| `tick` | `tick_count`, `maintenance_pressure`, `recovery_need`, `valence_proxy`, `arousal_proxy`, `instability_index` |
| `memory_decay` | `entry_id`, `decay_weight` |
| `spontaneous_recall` | `entry_id`, `retrieval_count` |
| `structure_observation` | `tick_count`, `state_geometry_status`, `iit_proxy_status`, `criticality_proxy_status`, `coupling_gate_status`, `recursion_events` |
| `recursion_step` | `mode`, `depth`, `prior_strength`, `self_model_strength`, `prediction_horizon`, `output_suppressed`, `spontaneous_recall_input` |
| `report_event` | `report_trace_id`, `prompt_length`, `response_length`, `response_text`, `response_truncated` |
| `report_error` | `error_type` |
| `review_state_change` | `from_state`, `to_state` |

Example:

```json
{
  "payload": {
    "entry_id": "uuid",
    "retrieval_count": 1
  }
}
```

## Claim Fields

`evidence_level`:

- `low`
- `medium`
- `high`

`claim_level` defaults to:

- `instrument`

Report events, including LLM-generated text, default to `low` evidence and `instrument` claim level.

## Privacy Requirements

Logs must not include:

- credential values
- private auth values
- private environment values
- raw personal identifiers
- unreviewed raw external input

When external input must be linked across events, store a hash or stable local identifier rather than raw text.

## Query Example

```sql
SELECT
  date_trunc('day', timestamp) AS day,
  count(*) AS recall_count
FROM read_ndjson('observations/*.jsonl')
WHERE kind = 'spontaneous_recall'
GROUP BY day
ORDER BY day;
```

## Validation Rules

- Events reject unknown fields.
- Timestamps are explicit.
- Event IDs are unique.
- Parent event IDs refer to earlier events when present.
- Monthly rotation does not change event semantics.
- DuckDB views are rebuildable from JSONL.
