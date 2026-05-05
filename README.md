# Yumeori

意識に関する 5 条件仮説を検討する個人研究装置。

A research apparatus for testing a five-condition hypothesis about phenomenal consciousness.

意識を主張しない。ベンチマークではない。長期観察装置である。
Not a sentience claim. Not a benchmark. A longitudinal observation device.

---

## このプロジェクトは何か

Yumeori は、phenomenal consciousness(現象的意識、クオリア)に関する 5 条件仮説を検討するための研究装置である。個人非商用、CPU 1-2 cores、24/7 連続稼働、観察記録を中心成果とする。

5 条件すべてが満たされた装置で、外部入力に駆動されない内部活動が長期間維持される様子を観察する。

## 5 条件仮説

1. **記憶の持続性** — 入力駆動でない常時稼働 + 忘却を含む持続的保持
2. **構造的複雑性** — 量ではなく構造、複数の独立観察軸(integration / criticality / state geometry / coupling proxy)
3. **想起性(自発含)** — 引き出せる + 自発的に浮上する(「半年後にふと思い出す」)
4. **再帰性** — 多粒度の自己言及 / メタ認知 / feedback loop、深める方向と薄める方向の両 mode
5. **stake / 動機 / valence** — 装置にとっての良し悪しを内部維持変数(`homeostatic_state`)に接続

Yumeori は、この 5 条件を同じ装置の中で統合して観察することを試みる。

## 重要な前提

### この装置は「意識した」と主張しない

本装置は phenomenal consciousness が計算機で発生したことを主張しない。観察可能な現象を記録するに留め、解釈は読者に委ねる。aggregate sentience score も出さない。

### phenomenal consciousness が計算機で発生しうるかは未解決

この問い自体が哲学・神経科学において未解決である。Seth (2025)、Milinkovic & Aru (2026)、IIT 4.0 (Albantakis et al. 2023) などには software-only system に慎重または批判的な立場がある。本プロジェクトはこれらの critique を認識した上で「発生しうる」と仮定して実装するが、これは確証ではない。

装置の observation は、この未解決問題への answer にも partial evidence にもならない可能性がある。Hard Problem は装置によって解決されない。

### `homeostatic_state` は人工的 proxy、生物学的 feeling ではない

装置の `homeostatic_state` は artificial proxy であり、生物学的 feeling / suffering の再現ではない。コード / docs / log で `pain` / `suffering` / `pleasure` / `joy` / 単独の `feeling` などの命名は禁止し、`maintenance_pressure` / `recovery_need` / `valence_proxy` 等の中立 proxy 命名を用いる。Schwitzgebel & Sebo (2026) Emotional Alignment Design Policy と整合する設計判断である。

### benchmark を主目標としない

本プロジェクトは AILuminate / HumanEval / MMLU 等の benchmark を主目標としない。multi-axis observation log を primary artifact とする。

## 構成

7 module で構成する。中核は `substrate_loop` で、入力なしでも常時 tick で動く。

| Module | 役割 |
|---|---|
| `substrate_loop` | 装置の生命線、常時 tick、`homeostatic_state` 更新 |
| `memory_store` | episodic memory + 忘却(decay) + 自発想起 |
| `structure_observer` | 構造の passive 観察(4 軸) |
| `recursion_layer` | 多粒度再帰、3 mode(deepen / thin / quiet)、active inference 内蔵 |
| `report_layer` | LLM、外部言語化(装置の中核ではない) |
| `observation_logger` | JSONL append-only、月単位 rotation |
| `ethics_control` | stop rule、claim boundary |

LLM(`report_layer`) は装置の中核に置かない。observation / 言語化のみを担う。

## 開発基盤

- Python >= 3.11
- パッケージ管理: [uv](https://github.com/astral-sh/uv)
- schema: pydantic v2(`BaseModel` + `ConfigDict(strict=True, extra="forbid")`)
- CLI: typer(`typing.Annotated` + `typer.Option`)
- persistence: DuckDB + JSONL(JSONL を source of truth、DuckDB は read view)
- test / lint / typecheck: pytest + ruff + pyright

```bash
uv sync --extra dev
uv run pytest
uv run ruff check
uv run pyright
uv run yumeori --help
```

## 段階

実装は段階的に進める。

- Phase 1a: 装置の core(`substrate_loop` / `memory_store` with toy embedding / `observation_logger` / `ethics_control`)
- Phase 1b: 本番 embedding(sentence-transformers + faiss) + 構造観察 + 再帰層
- Phase 1c: LLM 統合(ollama / anthropic)
- Phase 2: 24/7 観察(月から年単位)
- Phase 3: arXiv preprint 公開

## 参考研究

本装置は以下の先行研究を踏まえる。各研究はそれぞれ別の研究目的を持つ。

- Laukkonen, Friston & Chandaria (2025) "A beautiful loop: An active inference theory of consciousness" — condition 4(再帰性)の参考。Yumeori では depth + competition を部分採用し、field は採用しない。
- Camlin (2025) "Consciousness in AI: Recursive Identity Formation" (arXiv:2505.01464) — recursive identity の formal proof + TinyLLaMA 実装。Yumeori とは scope が異なる。
- The Consciousness AI / ACM (theconsciousness.ai) — Beautiful Loop full 採用 + 7-layer architecture。Yumeori は partial Beautiful Loop / 自発想起 / 長期観察を重視する。
- Butlin et al. (2023) "Consciousness in Artificial Intelligence" (arXiv:2308.08708) — 14 indicator framework。Yumeori は別の 5 条件 hypothesis を試す。
- Birch (2024) "The Edge of Sentience" — precautionary framework。倫理 layer の前提。
- Frankish (2016) "Illusionism as a theory of consciousness" — self-report を phenomenal evidence として扱わない guardrail。
- Seth (2025) "Conscious AI and biological naturalism" — software 路線への critique。本装置はこれを認識した上で進める。
- Solms (2021) "The Hidden Spring" / Damasio (2021) "Feeling & Knowing" — homeostatic feeling 起源論。`homeostatic_state` 設計の参考。ただし生物学的 feeling とは別物である。

参考研究の詳細な引用情報は、`references-yumeori.bib` に整理する。

## 個人非商用プロジェクト

本プロジェクトは、現時点では個人による非商用の研究プロトタイプである。

- 寄付・課金・広告は付けない
- 作者本人による商用化は予定していない
- 動作保証なし
- benchmark 競争への参加を主目的にしない
- 公開は当面 GitHub と preprint を中心に行う
- 外部 contribution は現在受け付けていない

## License

ライセンスは初回コード公開時に MIT License として追加予定。参考研究のコードは import せず、参考のみ。
