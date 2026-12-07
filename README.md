# MCP Tool Search Gateway — Engineering Case Study

Editorial repository for the technical case study accompanying **[tayier-ai/tool-search-codemode-mcp](https://github.com/tayier-ai/tool-search-codemode-mcp)**.

- **Author & Portfolio:** [www.tayier-ia.fr](https://www.tayier-ia.fr) · [GitHub (@tayier-ai)](https://github.com/tayier-ai)
- **Software Repository:** [tayier-ai/tool-search-codemode-mcp](https://github.com/tayier-ai/tool-search-codemode-mcp) (`v1.3.2` Open-Core runtime / `v1.3.0` benchmark campaign)

---

## Repository Contents

- [`article/article-en.md`](./article/article-en.md) & [`article/article-fr.md`](./article/article-fr.md) — Full DEV.to engineering article (`v7.6`, English & French).
- [`benchmarks/comparison-tables.md`](./benchmarks/comparison-tables.md) — Consolidated Tables A–G verified against 9 raw JSON logs (`90` main scored LLM runs + `1` isolated `qwen2.5:1.5b` Config C check = `91` recorded entries).
- [`benchmarks/raw-data/`](./benchmarks/raw-data/) — Unedited JSON outputs from Baseline V1, `v1.3.0` single-run observation, `v1.3.0` `3x` validation, the 45-run cross-provider small-model & temperature campaign, and the `44`-server / `411`-tool real-fleet live `stdio` benchmark.
- [`reports/`](./reports/) — 8 technical engineering reports preserved in full *(internal editorial audit `07` omitted)*:
  1. [Report 01 — Project Genesis & Raw Context (2026-11-30)](./reports/report-01.md)
  2. [Report 02 — Ecosystem Web Sources (2026-11-30)](./reports/report-02.md)
  3. [Report 03 — Baseline V1 Report on Qwen 1.5B (2026-12-02)](./reports/report-03.md)
  4. [Report 04 — Multi-Model Comparison V1 (2026-12-02)](./reports/report-04.md)
  5. [Report 05 — Injection-by-Injection Observation & v1.3.0 Fixes (2026-12-02)](./reports/report-05.md)
  6. [Report 06 — Final 3x Validation on Bonsai 4B & DeepSeek Chat (2026-12-02)](./reports/report-06.md)
  8. [Report 08 — Cross-Provider Latest Small Models (`gpt-5.4-nano`, `claude-haiku-5.5`, `gemini-3.8-flash`) & Temperature `0.0` vs `0.7` (2026-12-03)](./reports/report-08.md)
  9. [Report 09 — Real `44`-Server / `411`-Tool Workspace Fleet & Live `stdio` Execution (2026-12-04)](./reports/report-09.md)
- [`assets/diagrams/`](./assets/diagrams/) — Real sequence trace, before/after failure diagram, measured Injection-1 chart, 3-provider small-model chart, and `411`-tool vs Gateway chart (`fig_01`–`fig_05`).
- [`benchmarks/harness/`](./benchmarks/harness/) — Scripts used to run the campaigns and draw the diagrams (`25`-tool campaigns use a deterministic `BenchProxy` stub; the `411`-tool campaign executes real `stdio` JSON-RPC 2.0 against `target-server-alpha.service_health_ping`).
- [`assets/images/`](./assets/images/) — Article cover visual.
- **Policies & Licensing:** [LICENSE](./LICENSE) (`CC BY 4.0` for docs/data/diagrams, `MIT` for harness scripts) · [SECURITY.md](./SECURITY.md) · [CONTRIBUTING.md](./CONTRIBUTING.md)
