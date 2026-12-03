"""Generate Fig 04 from openrouter_small_models_temp_2026-12-03.json."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path.cwd()
RAW = ROOT / "articles" / "25_MCP_36_TOOL_SEARCH" / "doc_source" / "openrouter_small_models_temp_2026-12-03.json"
OUT_DIRS = [
    ROOT / "articles" / "25_MCP_36_TOOL_SEARCH" / "publication" / "media",
    Path(r"C:\Users\ntpar\.gemini\antigravity\brain\ce45569a-a55d-42a6-a8c6-76b8c238b2c1\scratch\mcp-tool-search-engineering-case-study\assets\diagrams"),
]
BG, FG, CY, GR, AM, PP, GY = "#0B1120", "#E6EDF7", "#22D3EE", "#34D399", "#F59E0B", "#A78BFA", "#94A3B8"

d = json.load(open(RAW, encoding="utf-8"))
models = ["openai/gpt-5.4-nano", "anthropic/claude-haiku-5.5", "google/gemini-3.8-flash"]
short = ["gpt-5.4-nano\n(OpenAI)", "claude-haiku-5.5\n(Anthropic)", "gemini-3.8-flash\n(Google)"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))
fig.patch.set_facecolor(BG)
for ax in (ax1, ax2):
    ax.set_facecolor(BG)
    ax.tick_params(colors=FG)
    for s in ax.spines.values():
        s.set_color(GY)

# Left: Injection 1 tokens (A vs C at T=0.0)
w = 0.34
t1_a = [d["models"][m]["A_classic_25_T0_0"]["summary"]["turn1_prompts"][0] for m in models]
t1_c = [d["models"][m]["C_gateway_6_T0_0"]["summary"]["turn1_prompts"][-1] for m in models]
b1 = ax1.bar([i - w / 2 for i in range(3)], t1_a, w, color=AM, label="A: 25 direct tools (T=0.0)")
b2 = ax1.bar([i + w / 2 for i in range(3)], t1_c, w, color=CY, label="C: Gateway 6 tools (T=0.0)")
for b, v in zip(b1, t1_a):
    ax1.text(b.get_x() + b.get_width() / 2, v + 45, str(v), ha="center", color=FG, fontsize=9)
for b, v in zip(b2, t1_c):
    ax1.text(b.get_x() + b.get_width() / 2, v + 45, str(v), ha="center", color=FG, fontsize=9)
ax1.set_xticks(range(3)); ax1.set_xticklabels(short, color=FG)
ax1.set_ylim(0, 3350)
ax1.set_ylabel("Injection-1 prompt tokens", color=FG)
ax1.set_title("Injection-1 footprint across 3 provider tokenizers (25 tools)", color=FG, fontsize=10.5)
ax1.legend(facecolor="#13203A", edgecolor=GY, labelcolor=FG)

# Right: Cumulative avg latency (ms) across A T=0.0, C T=0.0, D T=0.0, D T=0.7 (45/45 passed)
w2 = 0.2
cells = [
    ("A_classic_25_T0_0", -1.5 * w2, AM, "A (T=0.0)"),
    ("C_gateway_6_T0_0", -0.5 * w2, CY, "C (T=0.0)"),
    ("D_gateway_skills_T0_0", 0.5 * w2, GR, "D (T=0.0)"),
    ("D_gateway_skills_T0_7", 1.5 * w2, PP, "D (T=0.7)"),
]
for ck, off, col, lab in cells:
    vals = [round(d["models"][m][ck]["summary"]["avg_ms"] / 1000, 2) for m in models]
    bars = ax2.bar([i + off for i in range(3)], vals, w2, color=col, label=lab)
    for b, v in zip(bars, vals):
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.18, f"{v:.1f}s", ha="center", color=FG, fontsize=7.8)
ax2.set_xticks(range(3)); ax2.set_xticklabels(short, color=FG)
ax2.set_ylabel("Mean end-to-end latency (seconds)", color=FG)
ax2.set_title("45/45 passed (100% strict 1->2->3 order at T=0.0 & T=0.7)", color=FG, fontsize=10.5)
ax2.legend(facecolor="#13203A", edgecolor=GY, labelcolor=FG)

for out in OUT_DIRS:
    fig.savefig(out / "fig_04_cross_provider_small_models.png", dpi=150, facecolor=BG, bbox_inches="tight")
plt.close(fig)
print("Saved fig_04_cross_provider_small_models.png")
