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
  "notes": ""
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

初期 event kind:

- `tick`
- `memory_write`
- `memory_decay`
- `retrieval`
- `spontaneous_recall`
- `structure_sample`
- `recursion_mode_change`
- `report`
- `review_state_change`
- `archive`

## Payload Fields

Events may include typed payloads.

```json
{
  "substrate_state": {},
  "memory_event": {},
  "structure_event": {},
  "recursion_event": {},
  "report_event": {},
  "ethics_event": {}
}
```

Unused payloads should be omitted or set to `null`。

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
