# 設計

Yumeori は、現象的意識(phenomenal consciousness)に関する 5 条件仮説を検討するための個人非商用の研究装置である。本装置は意識の成立を主張しない。主な成果物は、長期稼働によって得られる観察記録である。

## 5 条件仮説

Yumeori は、以下の 5 条件を同じ装置の中で統合して観察する。

1. **記憶の持続性**: 入力がない間も保持と忘却が続くこと。
2. **構造的複雑性**: 単一スコアではなく、複数の観察軸で構造を記録すること。
3. **想起性**: 要求に応じた検索だけでなく、低頻度の自発想起を持つこと。
4. **再帰性**: 深める、薄める、静めるという複数 mode の自己参照処理を持つこと。
5. **stake proxy**: 内部維持変数が装置の調整に関わること。

これは作業仮説であり、5 条件が意識の十分条件であるとは主張しない。

## 構成

装置は 7 module で構成する。

| Module | 役割 |
|---|---|
| `substrate_loop` | 常時 tick と `homeostatic_state` 更新。 |
| `memory_store` | episodic memory、忘却、要求検索、自発想起。 |
| `structure_observer` | 構造 marker の受動的な観察。 |
| `recursion_layer` | deepen / thin / quiet mode の再帰処理。 |
| `report_layer` | 外部言語化。装置の中核には置かない。 |
| `observation_logger` | JSONL append-only event log。 |
| `ethics_control` | claim boundary、review state、stop rule。 |

中核は `substrate_loop` である。`report_layer` は言語化のための外付け layer とし、self-report を現象的意識の直接 evidence として扱わない。

## 実行モデル

装置は tick 単位で動く。各 tick で maintenance variables を更新し、memory decay を適用し、条件が揃えば spontaneous recall を発火させ、recursion mode を更新し、event を記録する。

初期 parameter は以下とする。

| 項目 | 初期値 |
|---|---|
| tick interval | 10 seconds |
| memory decay time constant | 30 days |
| decay floor | 0.05 |
| spontaneous recall rate | 1 per 100 ticks |
| spontaneous recall weights | state similarity 0.4 / random 0.2 / valence proxy 0.2 / recency 0.2 |
| structure observer sampling | 1 per 100 ticks |
| maximum recursion depth | 2 |
| thin mode pressure threshold | 0.7 |
| quiet mode recovery threshold | 0.2 |
| review threshold | 5 markers |
| toy embedding dimension | 128 |

これらは初期値であり、観察記録を見ながら調整する。

## 永続化

JSONL を記録の正本とし、DuckDB は query view として使う。

- log は append-only とする。
- 月単位で rotation する。
- raw observation logs は原則非公開とする。
- index や derived table は JSONL から再構築可能にする。

## 開発段階

| Stage | 範囲 |
|---|---|
| 1a | `substrate_loop`, toy embedding 版 `memory_store`, `observation_logger`, `ethics_control`, `NullReportLayer`。 |
| 1b | production embedding、vector index、`structure_observer`、`recursion_layer`、persistent DuckDB view。 |
| 1c | strict claim boundary 付きの LLM-backed `report_layer`。 |
| 2 | 長期観察と ablation。 |
| 3 | preprint と選定済み public artifacts。 |

## 対象外

- 意識や sentience の成立を主張すること。
- aggregate sentience score を作ること。
- benchmark performance を主成果にすること。
- LLM self-report を直接 evidence として扱うこと。
- 先行研究の code を取り込むこと。
