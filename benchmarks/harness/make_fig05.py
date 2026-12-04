"""Generate Fig 05 comparing A_classic_411 vs C_gateway_6 across 411 real tools / 44 real servers."""
import json, statistics
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAW = Path(__file__).resolve().parent.parent / "raw-data" / "real_411_fleet_benchmark_2026-12-04.json"
OUT_DIR = Path(__file__).resolve().parents[2] / "assets" / "diagrams"
BG, FG, CY, AM, RD, GY = "#0B1120", "#E6EDF7", "#22D3EE", "#F59E0B", "#F87171", "#94A3B8"

d = json.load(open(RAW, encoding="utf-8"))
models = ["openai/gpt-5.4-nano", "anthropic/claude-haiku-5.5", "google/gemini-3.8-flash"]
short = ["gpt-5.4-nano\n(OpenAI)", "claude-haiku-5.5\n(Anthropic)", "gemini-3.8-flash\n(Google)"]

a_vals = [d["models"][m]["A_classic_411"][0]["cum_prompt"] for m in models]
c_vals = [round(statistics.mean(r["cum_prompt"] for r in d["models"][m]["C_gateway_6"])) for m in models]

fig, ax = plt.subplots(figsize=(10.5, 5.4))
fig.patch.set_facecolor(BG); ax.set_facecolor(BG); ax.tick_params(colors=FG)
for s in ax.spines.values():
    s.set_color(GY)

w = 0.36
bars_a = ax.bar([i - w / 2 for i in range(3)], [v / 1000 for v in a_vals], w, color=[AM, AM, RD], label="A: All 411 real schemas loaded upfront")
bars_c = ax.bar([i + w / 2 for i in range(3)], [v / 1000 for v in c_vals], w, color=CY, label="C: Gateway #36 (6 tools + live stdio)")

for i, (b, v) in enumerate(zip(bars_a, a_vals)):
    if v == 0:
        ax.text(b.get_x() + b.get_width() / 2 - 0.03, 5.0, "HTTP 400\n(rejected)", ha="center", va="bottom", color=RD, fontsize=8.8, fontweight="bold")
    else:
        ax.text(b.get_x() + b.get_width() / 2, v / 1000 + 3.0, f"{v:,} tok", ha="center", color=FG, fontsize=9.2, fontweight="bold")

for i, (b, v) in enumerate(zip(bars_c, c_vals)):
    lbl = f"{v:,} tok\n(-{100*(1 - v/a_vals[i]):.1f}%)" if a_vals[i] > 0 else f"{v:,} tok\n(3/3 PASS)"
    ax.text(b.get_x() + b.get_width() / 2 + 0.03, v / 1000 + 3.0, lbl, ha="center", color=CY, fontsize=8.6, fontweight="bold")

ax.set_xticks(range(3)); ax.set_xticklabels(short, color=FG)
ax.set_ylim(0, 198)
ax.set_ylabel("Cumulative prompt tokens (thousands)", color=FG)
ax.set_title("Real 44-server / 411-tool fleet + live stdio ping: Direct A vs Gateway #36 C", color=FG, fontsize=11.5, fontweight="bold")
ax.legend(facecolor="#13203A", edgecolor=GY, labelcolor=FG, loc="upper left")

fig.savefig(OUT_DIR / "fig_05_real_411_tools_vs_gateway.png", dpi=150, facecolor=BG, bbox_inches="tight")
plt.close(fig)
print("Saved fig_05_real_411_tools_vs_gateway.png")
