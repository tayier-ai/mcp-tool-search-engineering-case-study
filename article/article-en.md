---
title: 'Building an MCP Tool Search Gateway: What Three LLMs Taught Me About Context, Discovery and Orchestration'
published: false
description: 'Why I built a vendor-neutral MCP gateway next to the native tool-search features of Anthropic, OpenAI and Antigravity - with the injection-by-injection traces, the failures, the fixes, and the limits.'
tags: mcp, ai, agents, opensource
cover_image: https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/images/cover_article_25_en_v2_2026-12-07.jpg
ai_disclosure_level: some_ai
---

> I did not build another MCP server to add more tools. I built a gateway so that connecting more tools does not mean consuming more context - then I tested it on three LLMs to find out where it breaks. This article keeps the failures in.

**In one minute**

- **Problem:** every MCP tool schema normally lands in the prompt on turn 1.
- **What exists:** Anthropic, OpenAI and Google Antigravity already ship native deferred tool loading. If you live on one of those stacks, use it.
- **What I built:** `tool-search-codemode-mcp`, an independent gateway (6 meta-tools) that adds on-demand Skills, self-healing errors, an ordering gate and provider adapters - useful where native deferred loading is not available (local models, cost-optimised APIs, hosts without it).
- **What I measured:** on 25 tools, injection 1 drops 21–60 % (local 4B 9/9, DeepSeek 7/9, small cloud models 45/45 at `T=0.0` & `T=0.7`), though cumulative latency stays higher at 25 tools; then on a **real 44-server / 411-tool workspace fleet** with **live `stdio` execution** (zero stub), the gateway cut total prompt tokens by **90.2 % on `gpt-5.4-nano`** (`66,435` → `6,513`) and **91.8 % on `claude-haiku-5.5`** (`153,250` → `12,588`), while bypassing an `HTTP 400` name error that broke direct loading on `gemini-3.8-flash` (`3/3` pass via gateway).
- **What I did not do:** run inside an interactive IDE chat UI loop (the 411-tool test ran the real gateway over OpenRouter + real `stdio` child servers) or benchmark Anthropic/OpenAI native `defer_loading` head-to-head.
- **Direct Links:** [Source Code (`v1.3.2`)](https://github.com/tayier-ai/tool-search-codemode-mcp) · [Release `v1.3.2` (`.whl`)](https://github.com/tayier-ai/tool-search-codemode-mcp/releases/tag/v1.3.2) · [Case Study & 8 Reports](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study) · [Comparison Tables (A–G)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/comparison-tables.md) · [9 Raw JSON Logs (`90` runs)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/tree/main/benchmarks/raw-data)

---

## 1. Why this exists

I run several MCP servers across IDEs and my own agent backends. Each server contributes its `tools/list` JSON schemas, and every schema is typically injected at **Injection 1** - the first prompt - before the model has even read the user's request. On the 25-tool catalog used here, injection 1 costs roughly 1,600-2,600 prompt tokens (system prompt and task included), resent on every turn of the loop.

Anthropic quantifies the same problem at larger scale in its engineering post _Advanced tool use_ (24 Nov 2025): 58 tools ≈ 55K tokens before the conversation starts, a traditional load of ~77K tokens versus ~8.7K with tool search (an 85 % reduction), and tool-selection accuracy on their MCP evaluation going from 49 % to 74 % (Opus 4) and 79.5 % to 88.1 % (Opus 4.5). Source: https://www.anthropic.com/research/advanced-tool-use

So the problem is real and documented. Yet there is a second, deeper reason many engineering teams still hesitate to ship AI agents into everyday software production: **reliability seems to depend on fragile prompt engineering**. If an agent only works when a specialist writes a 30-line structured prompt on every turn, ordinary users cannot pilot it in plain natural language, and it cannot act as a dependable software component.

The goal of this project is **Context Engineering over user Prompt Engineering**: shifting behavioral control out of brittle user prompts and into structured, versioned runtime context (compact MCP tool contracts, on-demand `SKILL.md` rules, explicit `next_action` directives, and self-healing error feedback). When the runtime supplies clear, step-by-step context at every injection, a user can type one plain sentence — _"Check the payment status of invoice INV-2026-042"_ — and even a small local `4B` model can execute predictably.

The question I still had to answer honestly was: _why build anything, if the vendors already solved deferred loading?_

## 2. Why not just use the native solutions

| Stack                                                                              | Native mechanism                                                                                           | Verified how                                                          | My advice                                     |
| :--------------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------- | :-------------------------------------------- |
| Anthropic API                                                                      | `defer_loading: true` + Tool Search Tool (regex / BM25)                                                    | Read the Anthropic post above                                         | **Use it** on pure Anthropic stacks           |
| Google Antigravity                                                                 | Lazy tool loading is the **default**; `eager` opt-in per tool; schema read on demand, then `call_mcp_tool` | Read https://antigravity.google/docs/mcp                              | **Use it** inside Antigravity                 |
| OpenAI Responses API                                                               | `tool_search` + `defer_loading: true` on functions, namespaces, and MCP servers (`gpt-5.4` and later)      | Read https://developers.openai.com/api/docs/guides/tools-tool-search/ | **Use it** on pure OpenAI (`gpt-5.4+`) stacks |
| Local models (Ollama, vLLM), OpenRouter-class APIs, MCP hosts without lazy loading | Nothing I could rely on                                                                                    | My own setup                                                          | **This is the gap I built for**               |

Earlier drafts of this article claimed that IDEs "load everything upfront". For Antigravity that is **wrong** - I removed it.

What the gateway adds on top of discovery, organized in **three layers** (all 90 LLM evaluation runs below tested Layers 1 & 2 via `discover -> read_skill -> invoke`; I did **not** benchmark Layer 3's AST runner inside those LLM runs):

1. **Pillar 1 — Progressive Tool Discovery** (`tool_search_discover`): Keeps 400+ tool schemas out of Injection 1, returning only compact ranked hits and schema hints on demand.
2. **Pillar 2 — Context & Skills Orchestration**: On-demand 2-level `SKILL.md` rules (`tool_search_read_skill`), explicit `next_action` step guidance, self-healing `TOOL_NOT_FOUND_RECOVERY` suggestions, and an opt-in **Skill prerequisite check** (`SKILL_READ_REQUIRED`, turn-level check—see Section 6 limits).
3. **Pillar 3 — Controlled Execution & Provider Adapters** *(complementary layer)*: Native Anthropic / OpenAI `defer_loading` payload adapter (`BuildDeferredToolsPayloadUseCase`), CLI/SDK, and an **AST-restricted in-process Python runner** (`code_mode_execute`, unit-tested only; not an OS container sandbox and not evaluated in the 90 LLM runs).

## 3. Architecture and the injection lifecycle

```text
 MCP servers (tools, schemas, resources, skills)
            |
            v
 +--------------------------------------------+
 |  tool-search-codemode-mcp gateway          |
 |  6 tools: discover, read_skill, invoke,    |
 |  inspect_workflow, code_mode_execute,      |
 |  get_pipelines                             |
 +--------------------------------------------+
     |                 |                 |
 MCP clients      local models       cloud APIs
 (IDE/desktop)    (Ollama/vLLM)      (native defer_loading payloads)
```

Code layout (Clean Architecture, one use case per file): `core/domain` (entities, ports), `core/application` (discover, read skill, invoke, inspect workflow, code mode, build deferred payload, init workspace), `core/infrastructure` (catalog scanner, stdio proxy, AST sandbox adapter), entry points `canal_mcp` (stdio server) and `canal_sdk_cli` (SDK + CLI). 25 source files, 2,123 lines.

**An "injection" is one request sent to the LLM.** The conversation history is resent each time, so every injection is larger than the previous one. The cycle ends at the first injection where the model answers in text with no tool call.

![Real injection-by-injection trace](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_01_real_sequence_bonsai_config_d.png)

This is a **real trace** (`bonsai-2:4b`, Config D, run 1 of 3, from `final_validation_3x_2026-12-02.json`):

| Injection | Prompt tokens | What the LLM receives                                                 | What the LLM answers                                                                    | What the gateway returns                                                                                                             |
| :-------: | :-----------: | :-------------------------------------------------------------------- | :-------------------------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------- |
|     1     |     1,104     | System prompt, the user task, **6 gateway tool schemas** (not the 25) | `tool_search_discover(query="invoice payment status INV-2026-042")`                     | 5 hits, `total_indexed_tools: 25`, and `next_action: "Call ONLY tool_search_read_skill first. Do NOT call invoke in the same turn."` |
|     2     |     1,572     | Injection 1 + the discover result                                     | `tool_search_read_skill(uri="mcp://skills/billing")`                                    | The skill rule ("pass invoice_id as INV-YYYY-NNN") and `next_action` to call `tool_search_invoke`                                    |
|     3     |     1,827     | Injection 2 + the skill text                                          | `tool_search_invoke(billing, billing_get_invoice_status, {invoice_id: "INV-2026-042"})` | The gate passes (skill was read) → proxy call → `{status: PAID, amount_eur: 1240.0}`                                                 |
|     4     |     2,021     | Injection 3 + the tool result                                         | Text: "The payment status of INV-2026-042 is **PAID** ... 1,240.00 EUR"                 | _End of cycle - no tool call_                                                                                                        |

Config C is the same without step 2 (3 injections). Config A has no gateway at all: the 25 schemas are in injection 1 and the model calls the tool directly (2 injections).

## 4. What it looks like when it fails, and the fix

![qwen before and after](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_02_qwen_before_after.png)

Baseline (`qwen2.5:1.5b`, Config C): at injection 1 the model **skipped discover and guessed** `invoke(billing, "invoice_status", {invoice_number})`. The gateway returned a raw error; at injection 2 the model gave up in plain text. Task not validated.

Reading it injection by injection, the causes were in the gateway, not only in the model:

1. A raw error is a dead end for a small model → **`TOOL_NOT_FOUND_RECOVERY`** returns top-3 candidates with `required_args`, `inputSchema` and `skill_uri`.
2. Tool descriptions were not directive → rewritten as action text ("never guess tool names").
3. After `discover`, the model did not know what to do (an intermediate run asked the user for an `invoice_id` that was already in the request) → **`next_action`**.
4. Skill order was only a suggestion (DeepSeek skipped `read_skill`) → opt-in **`SKILL_READ_REQUIRED` gate** (`enforce_skill_read=True`).

A fifth finding was a bug in my own harness: the skill tool takes `uri`, my runner assumed `skill_uri`. The gate exposed it on the first run. After the fixes, `qwen2.5:1.5b` passes Config C (3 injections) but still fails Config D - I read that as a capacity floor for two-hop orchestration at 1.5B and stopped forcing it.

## 5. Results

**Injection 1 cost, 25 tools, measured by the provider tokenizer** (prompt tokens, system prompt and task included in all configs):

![Injection 1 tokens](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_03_injection1_tokens_measured.png)

| Model                      | A: 25 tools | C: gateway  |           Reduction            |
| :------------------------- | :---------: | :---------: | :----------------------------: |
| qwen2.5:1.5b (baseline)    |    1,647    |     765     |             -54 %              |
| bonsai-2:4b (baseline)     |    2,327    |     996     |             -57 %              |
| deepseek-chat (baseline)   |    2,563    |    1,015    |             -60 %              |
| bonsai-2:4b (v1.3.0, 3x)   |    1,924    |    1,089    |             -43 %              |
| deepseek-chat (v1.3.0, 3x) | 2,232-2,582 | 1,102-1,352 | -39 % to -57 % (varies by run) |

The v1.3.0 gateway is heavier than the baseline gateway because the tool descriptions and `next_action` text are longer. That is a real cost of the fixes.

**Whole-task results, final campaign (3 repeats per cell, 25-tool catalog, one task):**

| Model         | Config | Pass | Strict order | Injections (avg) | Prompt tokens (avg per run, all injections) | Latency (avg) |
| :------------ | :----- | :--: | :----------: | :--------------: | :-----------------------------------------: | :-----------: |
| bonsai-2:4b   | A      | 3/3  |     3/3      |       2.0        |                    4,005                    |    32.8 s     |
| bonsai-2:4b   | C      | 3/3  |     3/3      |       3.0        |                    4,412                    |    48.0 s     |
| bonsai-2:4b   | D      | 3/3  |     3/3      |       4.0        |                    6,518                    |    50.5 s     |
| deepseek-chat | A      | 3/3  |     3/3      |       2.0        |                    4,666                    |     2.6 s     |
| deepseek-chat | C      | 3/3  |     3/3      |       3.0        |                    4,604                    |     3.4 s     |
| deepseek-chat | D      | 1/3  |     2/3      |       3.7        |                    5,442                    |     5.2 s     |

The two DeepSeek D failures: once it emitted `read_skill` and `invoke` **in the same turn** (order 1,2,2); once it followed 1,2,3 correctly but the API returned an empty one-token final message.

**The honest reading (and what model size changed):**

- **Structured context lets small models act like software components — above a capacity floor:** Under structured `next_action` and Skills guidance, `bonsai-2:4b` (a small 4B model running locally on CPU) passed **9/9 (100%)** from a single plain-language user sentence, strictly respecting `discover -> read_skill -> invoke` 3/3 times. Meanwhile, `qwen2.5:1.5b` recovered on 1-hop (`discover -> invoke`) once `next_action` was added, showing that moving prompt structure into MCP context reduces user prompt burden — while still revealing a capacity floor below `4B` for 2-hop Skills, and intra-turn parallelism edge cases on `deepseek-chat`.
- **Injection 1 is much cheaper, but the _total_ is not:** The gateway adds a round trip, and the 6 meta-tool schemas are resent on every turn. At 25 tools, C used 4,604 vs 4,666 prompt tokens on DeepSeek and was slower (3.4 s vs 2.6 s). On Bonsai the first A run (74 s) includes cold model loading, which inflates A's average; C and D were still slower than A.

### Cross-provider test on the latest small cloud models + temperature (`T=0.0` vs `T=0.7`)

To verify whether this architecture works consistently across major cloud labs' **newest low-cost small models**—and whether temperature `0.7` breaks tool orchestration—I ran a **45-run campaign** via OpenRouter (`3` repeats per cell, same 25-tool catalog and `BenchProxy` stub, `SKILL_READ_REQUIRED` gate enabled in D):

![Cross-provider small cloud models benchmark](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_04_cross_provider_small_models.png)

| Model                        |         Inj-1 A → C          | Pass A (`T=0.0`) | Pass C (`T=0.0` / `T=0.7`) | Pass D (`T=0.0` / `T=0.7`, strict `1→2→3`) | Mean latency A / C / D (`T=0.0`) |
| :--------------------------- | :--------------------------: | :--------------: | :------------------------: | :----------------------------------------: | :------------------------------: |
| `openai/gpt-5.4-nano`        |   `798` → `631` (`-20.9%`)   |     **3/3**      |     **3/3** / **3/3**      |             **3/3** / **3/3**              |   `1.6 s` / `2.4 s` / `2.8 s`    |
| `anthropic/claude-haiku-5.5` | `2,742` → `1,667` (`-39.2%`) |     **3/3**      |     **3/3** / **3/3**      |             **3/3** / **3/3**              |   `1.3 s` / `2.3 s` / `3.3 s`    |
| `google/gemini-3.8-flash`    |   `986` → `715` (`-27.5%`)   |     **3/3**      |     **3/3** / **3/3**      |             **3/3** / **3/3**              |   `3.7 s` / `9.9 s` / `8.2 s`    |

What this 45-run cross-provider campaign actually proved:

1. **45 / 45 (`100%`) strict `discover -> read_skill -> invoke` compliance:** `recovery_triggers=0` and `skill_gate_blocks=0` across all three providers (`T=0.0` and `T=0.7`). Well-structured MCP context enabled even small nano/haiku/flash models to behave predictably from a plain-language prompt.
2. **Temperature `0.0` vs `0.7` had zero impact on tool accuracy here, only minor output variance:** All `18/18` runs at `T=0.7` succeeded with exact tool names and parameters; `google/gemini-3.8-flash` emitted slightly more completion tokens at `T=0.7` (`380` vs `309` in C; `504` vs `469` in D), while `claude-haiku-5.5` was virtually identical. Still, `T=0.0–0.2` remains standard practice in production to minimize variance.
3. **Tokenizer differences matter for FinOps:** On the exact same 25-tool JSON, Injection 1 costs `798` tokens on OpenAI, `986` on Google, and `2,742` on Anthropic. And at 25 tools, cumulative prompt tokens over 3 turns are still higher in Gateway mode than direct A (`2,827` vs `1,665` on OpenAI; `6,362` vs `5,591` on Anthropic; `3,083` vs `2,120` on Google), confirming that gateway ROI begins at larger catalogs (`50–200+` tools) or Skills governance.

### Real-scale proof: 44 real servers, 411 real tools, and live `stdio` execution

To test whether that scaling projection holds outside a 25-tool synthetic stub, I ran `#36` against my **real monorepo MCP fleet (`44` servers, `411` tools)** and had each LLM execute a real read-only `stdio` health ping (`target-server-alpha.service_health_ping` returning `{"status": "HEALTHY", "architecture": "CLEAN_MODULAR_ARCHITECTURE"}`)—**zero stubs** (`T=0.0`, **`1` direct run `A` vs `3` gateway repeats `C` on `1` task**). Three separate metrics matter here: raw **JSON schema payload size** (`174,981` bytes upfront vs `3,092` bytes for the 6 gateway meta-tools, `-98.2%`), **Injection-1 prompt tokens**, and **cumulative prompt tokens** across all turns:

![Real 411-tool fleet vs Gateway #36](https://raw.githubusercontent.com/tayier-ai/mcp-tool-search-engineering-case-study/main/assets/diagrams/fig_05_real_411_tools_vs_gateway.png)

| Model (`OpenRouter`, `T=0.0`) | Config A (`411` schemas loaded directly, 1 run)                                               | Config C (Gateway `#36` + live `stdio`, 3 runs)                            | Measured Delta (`A → C`)                     |
| :---------------------------- | :-------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------- | :------------------------------------------- |
| `openai/gpt-5.4-nano`         | **PASS** (`2` inj) · Inj-1: `33,181` · Sum: **`66,435`** tok · `2.7 s`                        | **3/3 PASS** (`4` inj) · Inj-1: `1,072` · Avg: **`6,513`** tok · `3.1 s`   | **-96.8 % Inj-1** · **-90.2 % total tokens** |
| `anthropic/claude-haiku-5.5`  | **PASS** (`2` inj) · Inj-1: `76,575` · Sum: **`153,250`** tok · `3.2 s`                       | **3/3 PASS** (`4` inj) · Inj-1: `2,386` · Avg: **`12,588`** tok · `4.4 s`  | **-96.9 % Inj-1** · **-91.8 % total tokens** |
| `google/gemini-3.8-flash`     | **FAIL `HTTP 400 INVALID_ARGUMENT`** (digit-prefixed tool names rejected by Google AI Studio) | **3/3 PASS** (`5` inj) · Inj-1: `1,271` · Avg: **`10,017`** tok · `15.7 s` | **Shields Gemini (`0/1 → 3/3`)**             |

What this real 411-tool test proved:

1. **At 411 real tools, cumulative tokens drop by >90 %:** Unlike the 25-tool catalog, sending 411 schemas twice burned `66,435` tokens on `gpt-5.4-nano` and `153,250` tokens on `claude-haiku-5.5` for one ping—whereas Gateway `#36` passed **`9/9` (`100%`)** in **`6,513`–`12,588` total tokens** (at a `~0.4–1.3 s` latency cost on OpenAI/Anthropic).
2. **Schema normalization matters on heterogeneous fleets:** Google AI Studio rejected the raw 411-tool list (`HTTP 400`) because real workspace directories start with digits (`01_...`), whereas exposing `#36`'s 6 normalized meta-tools routed cleanly to the underlying `target-server-alpha` server.

## 6. Hard questions

**Is the code real, or hard-coded?** The gateway is real code (`v1.3.2` Open-Core runtime release over the `v1.3.0` benchmarked core): Clean Architecture modules with **`20` standalone tests (`20 passed` standalone; `35 passed` including private monorepo integration tests)**. The earlier 78 main runs (`25` tools, plus 1 isolated `qwen2.5:1.5b` Config C pre-check) used a deterministic stub target (`BenchProxy`) to isolate LLM orchestration; the follow-up **12 runs on 44 real servers / 411 tools** (`real_411_fleet_benchmark_2026-12-04.json`: `11` completed + `1` `HTTP 400` failure on Gemini direct) executed a **real child MCP server over `stdio` JSON-RPC 2.0** (`target-server-alpha.service_health_ping`, anonymized public server identifier) with zero stubs.

**Does it work in Antigravity / Cursor / Claude Desktop?** Partially verified: I tested the exact `mcp_config.json` stdio command from Antigravity locally end-to-end (`initialize`, `tools/list`, `skills/list`, `discover`, `read_skill`, `invoke`, `code_mode_execute` all succeeded against the 411-tool fleet), and verified the Antigravity schema cache (`54/55` configured servers = `513,189` bytes / `498` tools). Interactive IDE chat-UI loop testing across Cursor/Claude Desktop remains unverified.

**Is N=3 on one task a benchmark?** No. Across 90 total logged LLM runs (78 on 25 tools + 12 on 411 real tools), this is reproducible engineering evidence, not a broad multi-task statistical benchmark.

**Does it save money at scale?** **Verified at 411 tools:** yes—cumulative prompt tokens fell **-90.2 %** (`gpt-5.4-nano`) and **-91.8 %** (`claude-haiku-5.5`), whereas at 25 tools cumulative tokens and latency are still higher in gateway mode.

**Is Code Mode a sandbox? Was it benchmarked by the 90 LLM runs?** No on both counts. It is **AST-restricted in-process execution** (`no import`, `no eval/exec/open/getattr`, dunders & `try/except*` blocked, only `json`/`math`/`re`/`mcp`), NOT an OS/container sandbox. Code review also caught that `with ThreadPoolExecutor` blocked on `__exit__` after `timeout_sec` expired—fixed to `pool.shutdown(wait=False, cancel_futures=True)` (with a dedicated unit test), while pure CPU threads in Python still require Docker, seccomp, or Firecracker MicroVMs for untrusted multi-tenant isolation. Crucially, `code_mode_execute` was **only unit-tested**, not benchmarked across the 90 LLM runs.

**Was it built with AI coding agents?** Yes—I defined the Clean Architecture boundaries, protocol contracts, and evaluation criteria, used AI coding agents to accelerate implementation and test iterations, and verified every claim directly with pytest and 90 raw JSON eval runs. The reason to trust it is not my word: the tests, raw JSON logs, and harness scripts are published so anyone can inspect and rerun them.

**Does the Skill prerequisite check stop parallel calls?** No—it is a **turn-level prerequisite check, not a hard intra-turn ordering gate**. If a model emits `read_skill` and `invoke` in the same turn, `read_skill` executes first in the loop and satisfies the check. Strict intra-turn blocking requires per-turn explicit acknowledgement (not implemented).

**What about `temperature`?** In the local/DeepSeek `3x` series, `deepseek/deepseek-chat` ran at `temperature=0.0` (yet still showed 1 parallel turn and 1 empty 1-token stop across 3 runs) while `bonsai-2:4b` used Ollama's default temperature. In the follow-up OpenRouter 45-run benchmark comparing `T=0.0` vs `T=0.7` directly on `gpt-5.4-nano`, `claude-haiku-5.5`, and `gemini-3.8-flash`, **45/45** runs passed with strict ordering—proving that structured MCP context handles `T=0.7` cleanly on modern small models, while `T=0.0` alone does not guarantee determinism on every cloud endpoint.

## 7. Who it is for and how to try it

| You are                                                             | Use it for                                                                           |
| :------------------------------------------------------------------ | :----------------------------------------------------------------------------------- |
| A developer on an IDE or coding agent whose host lacks lazy loading | Keep daily servers loaded, discover the rest on demand (not verified in an IDE loop) |
| An engineer building agents on local models or cost-optimised APIs  | Progressive discovery + skills + error recovery in the agent loop                    |
| A backend targeting Anthropic or OpenAI natively                    | The SDK adapter that emits their `defer_loading` payloads from your MCP catalog      |

```bash
git clone https://github.com/tayier-ai/tool-search-codemode-mcp
cd tool-search-codemode-mcp
pip install -e .
pytest tests -q
mcp-tool-search init --target . --client all --command python
mcp-tool-search ping
```

```python
from canal_sdk_cli.sdk import ToolSearchCodeModeSdk

sdk = ToolSearchCodeModeSdk(enforce_skill_read=True)
hits = sdk.search_tools("invoice payment status", limit=3)
payload = sdk.build_native_tool_search_payload(mcp_tools, provider="anthropic")
```

To rerun the experiment (needs Ollama with `bonsai-2:4b` and an OpenRouter key): `python benchmarks/harness/run_final_validation_3x.py`.

## 8. Where to verify everything (Complete Repository & Report Index)

### Repositories & Release

- **Software Repository (Code, `20 passed` standalone / `35 passed` monorepo `v1.3.2`, SDK, CLI):** https://github.com/tayier-ai/tool-search-codemode-mcp
- **GitHub Release `v1.3.2` (`.whl` package):** https://github.com/tayier-ai/tool-search-codemode-mcp/releases/tag/v1.3.2
- **Engineering Case Study Repository (Reports, Tables, Diagrams, Raw JSONs):** https://github.com/tayier-ai/mcp-tool-search-engineering-case-study

### Consolidated Benchmark Tables, Raw JSONs & Reproduction Scripts (`90` LLM Runs)

- **Consolidated Comparison Tables (`Table A` to `Table G`):** [`benchmarks/comparison-tables.md`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/comparison-tables.md)
- **All 9 Unedited Raw JSON Datasets:** [`benchmarks/raw-data/`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/tree/main/benchmarks/raw-data) (`78` main 25-tool runs including the `45`-run temperature campaign, `+ 1` isolated `qwen2.5:1.5b` Config C pre-check, `+ 12` real 411-tool attempts = `91` recorded entries)
- **Benchmark & Diagram Generation Harness Scripts:**
  - `3x` Bonsai 4B / DeepSeek campaign: [`run_final_validation_3x.py`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/harness/run_final_validation_3x.py)
  - `45`-run OpenAI / Anthropic / Google + Temperature campaign: [`run_openrouter_small_models_temp.py`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/harness/run_openrouter_small_models_temp.py)
  - `411`-tool real fleet + live `stdio` benchmark: [`run_real_411_fleet_benchmark.py`](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/benchmarks/harness/run_real_411_fleet_benchmark.py)

### All 8 Chronological Technical Reports

_(Note: internal document `07` was an editorial version audit and is omitted from the technical reports.)_

1. [Report 01 — Project Genesis & Raw Context (2026-11-30)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-01.md)
2. [Report 02 — Verified External Ecosystem Sources (2026-11-30)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-02.md)
3. [Report 03 — Baseline V1 Report on Qwen 1.5B (2026-12-02)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-03.md)
4. [Report 04 — Multi-Model Comparison V1: Qwen 1.5B vs Bonsai 4B vs DeepSeek (2026-12-02)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-04.md)
5. [Report 05 — Injection-by-Injection Observation, Failure Root Causes & v1.3.0 Fixes (2026-12-02)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-05.md)
6. [Report 06 — Final `3x` Validation on Bonsai 4B & DeepSeek Chat with Skill Gate (2026-12-02)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-06.md)
7. [Report 08 — Cross-Provider Small Cloud Models (`gpt-5.4-nano`, `claude-haiku-5.5`, `gemini-3.8-flash`) & Temperature `0.0` vs `0.7` (2026-12-03)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-08.md)
8. [Report 09 — Real `44`-Server / `411`-Tool Monorepo Fleet & Live `stdio` Execution (2026-12-04)](https://github.com/tayier-ai/mcp-tool-search-engineering-case-study/blob/main/reports/report-09.md)

### Portfolio

- **Portfolio & Selected AI Systems (MCP Tool Search Gateway, LLM Security Gateway, Applied AI Deployments):** https://www.tayier-ia.fr

---

**About the author:** I am **Tayier**, an Applied AI & Forward Deployed Software Engineer focused on production LLM systems, MCP orchestration, evals, and AI security guardrails (Python/FastAPI, React/TypeScript, Docker, local Ollama & multi-provider APIs). Always happy to compare notes with engineering teams or explore Applied AI / Forward Deployed Engineer opportunities—reach out via [tayier-ia.fr](https://www.tayier-ia.fr) or [GitHub (@tayier-ai)](https://github.com/tayier-ai).

**Key takeaway:** Across small local 4B models and cloud entry-tier models (`gpt-5.4-nano`, `claude-haiku-5.5`, `gemini-3.8-flash`), **the quality of runtime context and orchestration provided to the model can matter as much as model size**—provided it is paired with deterministic controls and reproducible benchmarks.

*AI disclosure (`some_ai`): AI tools assisted with drafting, copyediting, and bilingual (EN/FR) translation of this article; system design, engineering execution, test verification, and all published benchmark metrics remain human-directed and verified directly against the raw JSON logs.*

If you run this gateway on another host or model, open an issue and tell me where it breaks.
