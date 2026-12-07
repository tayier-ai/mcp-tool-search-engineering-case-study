---
title: "You Cannot Eliminate LLM Hallucinations—Here Is How to Contain Them Without Rewriting Your Systems"
published: false
description: "Why bloated prompt/skill packs and legacy-rewrite fears stall enterprise AI adoption—and how bounded MCP Context Engineering lets even small 4B or nano models operate safely around existing systems."
tags: ai, mcp, architecture, enterprise
---

> I neither underestimate LLMs nor treat them as magic. You cannot eliminate hallucinations at the model layer—but you can reduce them and **contain them so they never contaminate your core business systems**.

## 1. Why engineering teams still hesitate to ship AI agents

Across developer communities (`r/mcp`, `r/ClaudeCode`, `r/LocalLLM`, GitHub) and enterprise AI adoption discussions, the hesitation rarely comes from a lack of model intelligence. It comes from four practical fears:

1. **Unpredictable token bills:** Loading dozens of MCP tools or large static files upfront burns context on every single turn. Anthropic's own engineering benchmark (*Advanced tool use*, Nov 24, 2025: https://www.anthropic.com/research/advanced-tool-use) showed 58 tools consuming roughly **55K tokens** before the conversation even begins (~77K traditional load vs ~8.7K with Tool Search), while the official [GitHub MCP Server](https://github.com/github/github-mcp-server) had to introduce configurable `toolsets` so teams would not flood every session.
2. **The giant prompt & skill pack trap:** Many workflows—and packaged "50-skill / giant prompt" bundles—still encourage dumping 300–500+ line instruction files (`CLAUDE.md` + dozens of skill files) into the startup prompt. In practice, developers report the exact opposite effect ("Context Rot"): irrelevant rules distract attention, invalidating prompt caches on every tweak and **increasing** the chance of parameter hallucinations.
3. **Fear of out-of-context mistakes:** When an agent moves from chatting to executing actions, security and engineering leaders worry about a model calling a real operation with guessed arguments or in the wrong context.
4. **Fear of rewriting existing systems:** Many organizations assume they must rebuild their ERP, CRM, or internal APIs before AI can safely touch them.

## 2. The realistic stance: reduce and isolate hallucinations, do not promise zero

Anyone promising "zero hallucinations" from a probabilistic model is selling hype. A language model predicts likely tokens; even at `temperature = 0.0`, edge-case errors still happen.

The right engineering goal is twofold:
- **Reduce hallucinations at the input:** Stop blinding the model with 50 files and 100 unused schemas upfront. Follow the **principle of least privilege for context**—show the model only the minimal index it needs right now, and load tool schemas or procedural rules on demand.
- **Contain hallucinations at the boundary:** Never let raw LLM text touch your database or execute business rules directly. Keep validation, permissions, and execution inside your existing deterministic software layer behind typed tool contracts.

If the model guesses an invalid tool name or argument inside that boundary, the error hits a deterministic gate and returns structured recovery guidance—it never contaminates your core data.

## 3. Reusing existing systems without breaking them

You do not need to throw away mature backend code to adopt AI. You wrap existing deterministic capabilities behind **bounded MCP tools**:

```text
User (1 plain sentence in natural language)
   │
   ▼
Small or Cloud LLM (interprets intent only; no direct DB/core access)
   │
   ▼  MCP Context Boundary (least-privilege context)
┌────────────────────────────────────────────────────────────────┐
│ 1. Compact directory + progressive search (tool_search_discover)│
│ 2. On-demand rules loaded only when needed (read_skill)         │
│ 3. Action-level step guidance (next_action)                     │
│ 4. Structured error gate (TOOL_NOT_FOUND_RECOVERY / Schema)     │
└────────────────────────────────────────────────────────────────┘
   │
   ▼
Existing Deterministic Business Systems (APIs, SQL, ERP, Rules)
```

Notice what changed for the human user:
- The user no longer writes a fragile 30-line structured prompt on every turn.
- They send plain natural language (*"Check the payment status of invoice INV-2026-042"*).
- The architecture—not human prompt wizardry—injects the right schema, rule, and next step at the exact turn needed.

## 4. What 78 real eval runs proved (including where small models work—and fail)

To verify whether this bounded approach works without paying frontier-model prices on every simple workflow, I tested my open-source gateway (**[`tool-search-codemode-mcp` v1.3.1](https://github.com/tayier-ai/tool-search-codemode-mcp)**, `v1.3.0` benchmark campaign) across **6 LLMs (`78` scored runs)** using a synthetic 25-tool catalog and a deterministic `BenchProxy` target (`INV-2026-042` → `PAID`).

*(Full engineering write-up & methodology: [Technical Case Study Repo](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study).)*

| Model tier tested | Result with bounded MCP context | Key takeaway for enterprises |
| :--- | :--- | :--- |
| **`qwen2.5:1.5b`** (local CPU) | Failed `1-hop` in v1.0; **recovered `1-hop`** after `next_action` fix; **failed `2-hop` Skills** | Shows a real capacity floor: tiny `1.5B` models still hallucinate text when chaining multiple jumps |
| **`bonsai-2:4b`** (local `100% CPU`) | **9 / 9 (`100%`)** across direct (`A`), gateway (`C`), and strict `1→2→3` Skills (`D`) | **Even a 4B local model** (keeping sensitive data on-premise) reliably routes tools from plain language |
| **`deepseek/deepseek-chat`** (`T=0.0`) | **3/3** in `A` & `C`; **1/3** strict pass in `D` (`1` parallel intra-turn call, `1` empty API stop) | Proves **`temperature = 0.0` alone is not enough**—strict turn-level gates matter |
| **`openai/gpt-5.4-nano`**, **`anthropic/claude-haiku-5.5`**, **`google/gemini-3.8-flash`** (`45` runs) | **45 / 45 (`100%`)** strict `1→2→3` order at both **`T=0.0` and `T=0.7`**, `0` error triggers | Cheap, fast cloud models handle structured MCP orchestration cleanly—saving frontier models for genuinely hard reasoning |

## 5. Honest boundaries before adopting this pattern

To make a trustworthy engineering decision, keep four limits clear:
1. **Reserve large frontier models for hard reasoning:** Small `4B` / `nano` / `haiku` / `flash` models excel at bounded routing when the context is well-structured, not open-ended architecture or deep synthesis.
2. **Latency vs Injection-1 tokens:** On a small 25-tool catalog, a `discover → invoke` gateway cuts Injection 1 by 21–60 %, yet total end-to-end latency is still slightly higher than loading all 25 tools directly because of the extra round-trip. Gateway ROI targets larger catalogs (`50–200+` tools) or strict Skills governance.
3. **AST validation is not a container:** If you expose multi-step Python Code Mode (`code_mode_execute`), AST checks block `import`/`open`/`eval` in-process, but untrusted multi-tenant workloads still require Docker/seccomp/gVisor isolation.
4. **Already on a single native vendor stack?** Google Antigravity documents native lazy tool loading ([docs](https://antigravity.google/docs/mcp)), Anthropic offers `defer_loading` ([post](https://www.anthropic.com/research/advanced-tool-use)), and OpenAI offers `tool_search` on `gpt-5.4+` ([docs](https://developers.openai.com/api/docs/guides/tools-tool-search/)). Use native loading when a single vendor fits; use a gateway when spanning local models, multi-provider backends, or on-demand Skills.

## 6. Inspect the code, all 8 reports, and raw data

- **Open-Source Gateway (`v1.3.1` + `.whl`):** https://github.com/tayier-ai/tool-search-codemode-mcp · [Release `v1.3.1`](https://github.com/tayier-ai/tool-search-codemode-mcp/releases/tag/v1.3.1)
- **Full Case Study (8 Technical Reports, Tables A–G, 9 Raw JSONs, 5 Diagrams):** https://github.com/tayier-ai/mcp-tool-search-engineering-case-study · [Comparison Tables](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/comparison-tables.md)
- **Author & Portfolio:** **Tayier** — Applied AI & Forward Deployed Engineer · [www.tayier-ia.fr](https://www.tayier-ia.fr) · [GitHub (@tayier-ai)](https://github.com/tayier-ai)
