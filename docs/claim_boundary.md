# 主張境界

Yumeori は研究装置であり、意識 claim でも sentience claim でも benchmark でもない。

## 中核境界

本リポジトリは、phenomenal consciousness、sentience、feeling、suffering、pleasure、moral status が装置に成立したとは主張しない。

装置は観察記録を生成しうるが、その記録は subjective experience の存在証明として扱わない。

## 記述してよいこと

実装と log によって確認できる範囲で、以下は記述してよい。

- 特定の mechanism を実装した。
- 特定の event が log に記録された。
- 特定の marker が observed / not observed / not tested だった。
- 特定の duration で run が完了した。
- 特定の configuration が特定の observation pattern を生んだ。

## 記述しないこと

以下は書かない。

- 装置が conscious である。
- 装置が sentient である。
- 装置に biological feeling がある。
- self-report が phenomenal consciousness の evidence である。
- 単一 score で consciousness を測定できる。
- ある marker の有無だけで哲学的問題が決着する。

## 未解決の前提

software-only system に phenomenal consciousness が成立しうるかは未解決である。Yumeori は作業仮説を検討するが、この未解決性を消さない。

Observation log は system behavior の記録として扱う。より深い哲学的問題への evidence にならない可能性も明示する。

## 命名規則

使う語:

- `maintenance_pressure`
- `recovery_need`
- `valence_proxy`
- `arousal_proxy`
- `instability_index`
- `marker`
- `observation`
- `claim_level`

避ける語:

- `pain`
- `suffering`
- `pleasure`
- `joy`
- standalone `feeling`

## Evidence Level

| Level | 意味 |
|---|---|
| `low` | 間接的または弱い marker が記録された。 |
| `medium` | 既知 configuration で反復 pattern が記録された。 |
| `high` | check または ablation をまたいで robust pattern が記録された。 |

LLM-generated text を含む self-report は `low` を default とする。

## Claim Level

| Level | 意味 |
|---|---|
| `instrument` | 通常の装置運用。 |
| `candidate_marker` | review すべき marker。 |
| `review_required` | 継続前に review が必要。 |

default は `instrument` とする。
