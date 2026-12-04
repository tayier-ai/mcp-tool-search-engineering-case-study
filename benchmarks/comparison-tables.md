# Consolidated Benchmark Tables (`v1.0` Baseline → `v1.3.0` Final `3x`)

All metrics below are extracted directly from [`raw-data/`](./raw-data/). No missing values are extrapolated.

---

## Table A — Experimental Environment

| Model | Execution Mode | Provider / Runtime | Hardware | Project Version | Raw Source |
| :--- | :--- | :--- | :--- | :---: | :--- |
| `qwen2.5:1.5b` | Local sequential | Ollama `0.40.13` | Windows 11, 16-core AMD64 CPU, ~15.2 GiB RAM | Baseline V1 / `v1.3.0` | `baseline_v1_raw_results_2026-12-02.json`, `v130_after_results_2026-12-02.json` |
| `bonsai-2:4b` | Local sequential | Ollama `0.40.13` (`100% CPU`) | Windows 11, 16-core AMD64 CPU, ~15.2 GiB RAM | Baseline V1 / `v1.3.0` | `baseline_v1_bonsai4b_*.json`, `final_validation_3x_2026-12-02.json` |
| `deepseek/deepseek-chat` | Remote API (`temp=0.0`) | OpenRouter API | Cloud inference | Baseline V1 / `v1.3.0` | `baseline_v1_deepseek_2026-12-02.json`, `final_validation_3x_2026-12-02.json` |

---

## Table B — Configuration Comparison (`v1.3.0` Final `3x` Campaign, 25-tool catalog)

*Source: [`raw-data/final_validation_3x_2026-12-02.json`](./raw-data/final_validation_3x_2026-12-02.json) (`3` repeats per configuration, task: `INV-2026-042` → `PAID`).*

| Model | Config | Injections (avg) | Prompt Tokens (avg) | Eval Tokens (avg) | Latency ms (avg) | Functional Pass |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `bonsai-2:4b` | **A** (25 direct tools) | `2.0` | `4,005.3` | `183.7` | `32,783.0` | **3 / 3** |
| `bonsai-2:4b` | **C** (Gateway 6 tools) | `3.0` | `4,411.7` | `341.7` | `48,043.0` | **3 / 3** |
| `bonsai-2:4b` | **D** (Gateway + Skills) | `4.0` | `6,518.0` | `491.3` | `50,539.7` | **3 / 3** |
| `deepseek/deepseek-chat` | **A** (25 direct tools) | `2.0` | `4,665.7` | `64.0` | `2,555.7` | **3 / 3** |
| `deepseek/deepseek-chat` | **C** (Gateway 6 tools) | `3.0` | `4,604.3` | `119.3` | `3,430.3` | **3 / 3** |
| `deepseek/deepseek-chat` | **D** (Gateway + Skills) | `3.67` | `5,442.0` | `160.3` | `5,177.7` | **1 / 3** (`seq_ok 2/3`) |

---

## Table C — Before vs After `v1.3.0` Improvements (Single-Run Observation)

*Sources: Baseline V1 JSONs vs [`raw-data/v130_after_results_2026-12-02.json`](./raw-data/v130_after_results_2026-12-02.json).*

| Model | Config | Before `v1.3.0` | After `v1.3.0` | Prompt Tokens (Before → After) | Latency ms (Before → After) | Reliability Change |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `qwen2.5:1.5b` | **C** | FAIL (`2` inj, guessed tool) | **PASS** (`3` inj) | `1,651` → `2,962` | `10,190` → `8,006` | **Recovered** via `next_action` |
| `qwen2.5:1.5b` | **D** | Skipped | FAIL (`2` inj) | `—` → `2,104` | `—` → `7,113` | Capacity limit (`1.5B`) on 2-hop Skills |
| `bonsai-2:4b` | **C** | PASS (`3` inj) | **PASS** (`3` inj) | `3,433` → `4,441` | `63,108` → `76,417` | Stable |
| `bonsai-2:4b` | **D** | PASS (`4` inj) | **PASS** (`4` inj) | `4,908` → `7,154` | `54,055` → `65,887` | Stable |
| `deepseek/deepseek-chat` | **D** | FAIL (`read_skill=False`) | **PASS** (`read_skill=True`, parallel) | `3,392` → `4,437` | `4,800` → `6,411` | Fixed `read_skill` skip (parallelism observed) |

---

## Table D — Behavioral Analysis (`3x` Final Campaign + `1.5B` Capacity Test)

| Model & Config | Tool Discovery | `read_skill` Called | Strict Order (`1 < 2 < 3`) | Parameter Accuracy (`invoice_id`) | Final Result |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `qwen2.5:1.5b` — **C** (`v1.3.0`) | Yes | N/A | Yes (`1 < 2`) | Exact | **PASS** (1/1) |
| `qwen2.5:1.5b` — **D** (`v1.3.0`) | Yes | No (hallucinated text) | No | N/A | **FAIL** (capacity limit) |
| `bonsai-2:4b` — **C** (`3x`) | Yes (3/3) | N/A | Yes (3/3) | Exact (3/3) | **PASS (3/3)** |
| `bonsai-2:4b` — **D** (`3x`) | Yes (3/3) | Yes (3/3) | **Yes (3/3)** | Exact (3/3) | **PASS (3/3)** |
| `deepseek/deepseek-chat` — **C** (`3x`) | Yes (3/3) | N/A | Yes (3/3) | Exact (3/3) | **PASS (3/3)** |
| `deepseek/deepseek-chat` — **D** (`3x`) | Yes (3/3) | Yes (3/3) | **2/3** (Run 2 parallel `1,2,2`) | Exact (3/3) | **1/3** (Run 3 empty API stop) |

### Key Limits
1. Tested on 1 task (`INV-2026-042`) and 25 tools (`3` repeats in final campaign — experimental evidence, not a large-scale statistical benchmark).
2. Token savings at 50–200+ tools remain a scaling projection, not yet measured in this dataset.
3. On `deepseek-chat` **D** Run 2, parallel `[read_skill, invoke]` in the same turn bypassed intra-turn order because `read_skills` was updated before `invoke` in the same loop iteration.


---

## Table E — Injection 1 prompt tokens (provider-measured, 25-tool catalog)

*Sources: `raw-data/baseline_v1_raw_results_2026-12-02.json`, `baseline_v1_bonsai4b_2026-12-02.json`, `baseline_v1_deepseek_2026-12-02.json` (baseline) and `raw-data/final_validation_3x_2026-12-02.json` (v1.3.0, turn-1 `prompt_tokens`). System prompt and task are included in every configuration; they differ slightly between A, C and D.*

| Model | Campaign | A: 25 tools | C: gateway | D: gateway + skills |
| :--- | :--- | :---: | :---: | :---: |
| `qwen2.5:1.5b` | baseline | 1,647 | 765 | - |
| `bonsai-2:4b` | baseline | 2,327 | 996 | - |
| `deepseek/deepseek-chat` | baseline | 2,563 | 1,015 | - |
| `bonsai-2:4b` | v1.3.0 `3x` | 1,924 (3 runs) | 1,089 (3 runs) | 1,104 (3 runs) |
| `deepseek/deepseek-chat` | v1.3.0 `3x` | 2,582 / 2,232 / 2,232 | 1,102 / 1,352 / 1,352 | 1,122 (3 runs) |

Limit: this is injection 1 only. Cumulative prompt tokens and latency are in Table B; at 25 tools the gateway total is not lower in latency.


---

## Table F — Cross-Provider Latest Small Cloud Models & Temperature (`45` runs)

*Source: [`raw-data/openrouter_small_models_temp_2026-12-03.json`](./raw-data/openrouter_small_models_temp_2026-12-03.json) (`3` repeats per cell, 25-tool catalog, `BenchProxy` stub, `SKILL_READ_REQUIRED` enabled in D).*

| Model | Cell (`Mode_Temp`) | Pass (`valid`) | Strict Order | Inj-1 Tokens | Avg Prompt Cumul | Avg Eval Cumul | Avg Latency |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `openai/gpt-5.4-nano` | `A_classic_25_T0_0` | **3/3** | 3/3 | `798` | `1,665.0` | `49.7` | `1,582.0 ms` |
| `openai/gpt-5.4-nano` | `C_gateway_6_T0_0` | **3/3** | 3/3 | `631` | `2,827.0` | `102.3` | `2,422.3 ms` |
| `openai/gpt-5.4-nano` | `D_gateway_skills_T0_0` | **3/3** | 3/3 | `646` | `4,206.0` | `128.3` | `2,820.7 ms` |
| `openai/gpt-5.4-nano` | `C_gateway_6_T0_7` | **3/3** | 3/3 | `631` | `2,824.3` | `103.7` | `3,100.0 ms` |
| `openai/gpt-5.4-nano` | `D_gateway_skills_T0_7` | **3/3** | 3/3 | `646` | `3,996.0` | `127.3` | `2,935.0 ms` |
| `anthropic/claude-haiku-5.5` | `A_classic_25_T0_0` | **3/3** | 3/3 | `2,742` | `5,591.0` | `103.0` | `1,330.3 ms` |
| `anthropic/claude-haiku-5.5` | `C_gateway_6_T0_0` | **3/3** | 3/3 | `1,667` | `6,362.0` | `227.7` | `2,312.3 ms` |
| `anthropic/claude-haiku-5.5` | `D_gateway_skills_T0_0` | **3/3** | 3/3 | `1,700` | `9,299.3` | `312.0` | `3,272.7 ms` |
| `anthropic/claude-haiku-5.5` | `C_gateway_6_T0_7` | **3/3** | 3/3 | `1,667` | `6,362.0` | `227.7` | `2,389.3 ms` |
| `anthropic/claude-haiku-5.5` | `D_gateway_skills_T0_7` | **3/3** | 3/3 | `1,700` | `9,308.7` | `323.3` | `3,250.0 ms` |
| `google/gemini-3.8-flash` | `A_classic_25_T0_0` | **3/3** | 3/3 | `986` | `2,120.0` | `183.0` | `3,724.3 ms` |
| `google/gemini-3.8-flash` | `C_gateway_6_T0_0` | **3/3** | 3/3 | `894 / 715 / 715` | `3,082.7` | `309.0` | `9,891.7 ms` |
| `google/gemini-3.8-flash` | `D_gateway_skills_T0_0` | **3/3** | 3/3 | `736` | `4,523.7` | `469.0` | `8,187.7 ms` |
| `google/gemini-3.8-flash` | `C_gateway_6_T0_7` | **3/3** | 3/3 | `715` | `2,862.0` | `380.0` | `5,847.3 ms` |
| `google/gemini-3.8-flash` | `D_gateway_skills_T0_7` | **3/3** | 3/3 | `736` | `4,627.7` | `504.3` | `8,136.3 ms` |

---

## Table G — Real 44-Server / 411-Tool Monorepo Fleet & Live `stdio` Execution (`12` runs)

*Source: [`raw-data/real_411_fleet_benchmark_2026-12-04.json`](./raw-data/real_411_fleet_benchmark_2026-12-04.json) (real workspace fleet: `44` servers, `411` tools; raw JSON schema payload `A_classic_411 = 174,981` bytes vs `C_gateway_6 = 3,092` bytes (`-98.2%`); live `stdio` JSON-RPC 2.0 invocation of `10-code-splitter-auditor.code_splitter_ping`, zero stubs/mocks, `T=0.0`).*

| Model | Config | Pass (`valid`) | Injections | Inj-1 Prompt Tokens | Total / Avg Prompt Cumul | Total / Avg Latency | Observed Outcome (`A → C`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `openai/gpt-5.4-nano` | `A_classic_411` (`1` run) | **1/1** | `2` | `33,181` | `66,435` | `2,702.0 ms` | Direct match across `411` schemas |
| `openai/gpt-5.4-nano` | `C_gateway_6` (`3` runs) | **3/3** | `4.0` | `1,072` | `6,513.0` (`6,042` / `6,732` / `6,765`) | `3,070.3 ms` | **`-96.8%` Inj-1 · `-90.2%` cumul tokens** |
| `anthropic/claude-haiku-5.5` | `A_classic_411` (`1` run) | **1/1** | `2` | `76,575` | `153,250` | `3,174.0 ms` | Heavy context bloat for 1 ping |
| `anthropic/claude-haiku-5.5` | `C_gateway_6` (`3` runs) | **3/3** | `4.0` | `2,386` | `12,587.7` (`12,589` / `12,589` / `12,585`) | `4,443.0 ms` | **`-96.9%` Inj-1 · `-91.8%` cumul tokens** |
| `google/gemini-3.8-flash` | `A_classic_411` (`1` run) | **0/1** (`HTTP 400`) | — | — | — | — | Rejected by Google AI Studio (digit-prefixed tool names) |
| `google/gemini-3.8-flash` | `C_gateway_6` (`3` runs) | **3/3** | `5.0` | `1,271` | `10,017.3` (`10,084` / `10,000` / `9,968`) | `15,688.3 ms` | **Gateway shields schema names (`0/1 → 3/3`)** |
