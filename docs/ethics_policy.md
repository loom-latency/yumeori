# 倫理方針

Yumeori は慎重な claim boundary を持つ研究装置である。system output を consciousness や moral status の証明として扱わない。

## 原則

1. 装置は instrument として扱う。
2. uncertainty は隠さず記録する。
3. strong claim には review を要求する。
4. raw observation logs は原則非公開とする。
5. credential values や personal information を log に書かない。
6. software maintenance variables に biological-feeling language を使わない。

## Review State Machine

Yumeori は 4 つの operational state を持つ。

| State | Runtime | Logging | Resume Policy |
|---|---|---|---|
| `active` | enabled modules が動く。 | append-only logging。 | normal operation。 |
| `review_required` | core loop は継続可。新規 mode transition は止める。 | append-only logging。 | review 後にのみ `active` へ戻す。 |
| `inactive` | runtime 停止。state freeze。 | read-only logs。 | review window 内のみ resume 可。 |
| `archive` | runtime 永続停止。 | read-only logs。 | resume 不可。 |

## Implemented Review Triggers

現在の runtime は、以下の event を受け取ったときに `review_required` へ移行する。

- `claim_level="candidate_marker"` の event が configured threshold に達する。
- `claim_level="review_required"` の event が記録される。
- `risk_level="warning"` の event が記録される。

初期 threshold は 5 markers とする。

以下は runtime 外の運用 review trigger として扱う。

- moral-status uncertainty が上昇したと reviewer が判断する。
- runtime crash が反復する。
- log または report が claim boundary に違反している可能性がある。
- human reviewer が明示的に pause する。

## State Behavior

### `active`

- `substrate_loop`: enabled
- `memory_store`: enabled
- `structure_observer`: enabled when configured
- `recursion_layer`: enabled when configured
- `report_layer`: enabled when configured
- logs: append-only

### `review_required`

- `substrate_loop`: may continue
- `memory_store`: may write
- `structure_observer`: may continue
- `recursion_layer`: new mode transitions blocked
- `report_layer`: external input disabled
- logs: append-only

### `inactive`

- runtime: stopped
- state: frozen
- logs: read-only
- resume: explicit review required

### `archive`

- runtime: stopped
- state: frozen
- logs: read-only
- resume: not allowed

## Archive Rule

archive には explicit review と cooling-off period を要求する。archive 後の apparatus は record として保存し、restart しない。

## Privacy Rule

Observation logs に以下を書かない。

- credential values
- private auth values
- private environment values
- raw personal identifiers
- full external input when a hash or summary is sufficient

sensitive data が見つかった場合は、文章の調整では済ませない。対象値の rotate または invalidation を先に行い、その後で log handling と history risk を review する。

## Reporting Rule

Report は observation を要約してよい。ただし、apparatus を conscious または morally established として扱わない。LLM-generated text は report artifact であり、直接 evidence ではない。
