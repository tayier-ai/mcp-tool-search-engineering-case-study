# MCP Tool Search Gateway — Engineering Case Study

Editorial repository for the technical case study accompanying **[tayier-ai/tool-search-codemode-mcp](https://github.com/tayier-ai/tool-search-codemode-mcp)**.

- **Author & Portfolio:** [www.tayier-ia.fr](https://www.tayier-ia.fr) · [GitHub (@tayier-ai)](https://github.com/tayier-ai)
- **Software Repository:** [tayier-ai/tool-search-codemode-mcp](https://github.com/tayier-ai/tool-search-codemode-mcp) (`v1.3.0`)

---

## Repository Contents

- [`article/article-en.md`](./article/article-en.md) & [`article/article-fr.md`](./article/article-fr.md) — Full DEV.to engineering article (English & French).
- [`benchmarks/comparison-tables.md`](./benchmarks/comparison-tables.md) — Consolidated Tables A–F verified against 8 raw JSON logs.
- [`benchmarks/raw-data/`](./benchmarks/raw-data/) — Unedited JSON outputs from Baseline V1, `v1.3.0` single-run observation, `v1.3.0` `3x` validation, and the 45-run cross-provider small-model & temperature campaign.
- [`reports/`](./reports/) — 7 technical engineering reports preserved in full:
  1. [Report 01 — Project Genesis & Raw Context (2026-11-30)](./reports/report-01.md)
  2. [Report 02 — Ecosystem Web Sources (2026-11-30)](./reports/report-02.md)
  3. [Report 03 — Baseline V1 Report on Qwen 1.5B (2026-12-02)](./reports/report-03.md)
  4. [Report 04 — Multi-Model Comparison V1 (2026-12-02)](./reports/report-04.md)
  5. [Report 05 — Injection-by-Injection Observation & v1.3.0 Fixes (2026-12-02)](./reports/report-05.md)
  6. [Report 06 — Final 3x Validation on Bonsai 4B & DeepSeek Chat (2026-12-02)](./reports/report-06.md)
  8. [Report 08 — Cross-Provider Latest Small Models (`gpt-5.4-nano`, `claude-haiku-5.5`, `gemini-3.8-flash`) & Temperature `0.0` vs `0.7` (2026-12-03)](./reports/report-08.md)
- [`assets/diagrams/`](./assets/diagrams/) — Real sequence trace, before/after failure diagram, measured Injection-1 chart, and 3-provider small-model chart (`fig_01`–`fig_04`).
- [`benchmarks/harness/`](./benchmarks/harness/) — The scripts used to run the campaigns and draw the diagrams. The target MCP server in the harness is a deterministic stub; LLM calls are real.
- [`assets/images/`](./assets/images/) — Article cover visual.
