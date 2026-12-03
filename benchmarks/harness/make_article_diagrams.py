"""Generate article diagrams from REAL benchmark data (final_validation_3x + baseline JSONs)."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path.cwd()
RAW = ROOT / "articles" / "25_MCP_36_TOOL_SEARCH" / "doc_source"
OUT_DIRS = [
    ROOT / "articles" / "25_MCP_36_TOOL_SEARCH" / "publication" / "media",
    Path(r"C:\Users\ntpar\.gemini\antigravity\brain\ce45569a-a55d-42a6-a8c6-76b8c238b2c1\scratch\mcp-tool-search-engineering-case-study\assets\diagrams"),
]
for d in OUT_DIRS:
    d.mkdir(parents=True, exist_ok=True)

BG, FG, CY, GR, AM, RD, GY = "#0B1120", "#E6EDF7", "#22D3EE", "#34D399", "#F59E0B", "#F87171", "#94A3B8"


def save(fig, name):
    for d in OUT_DIRS:
        fig.savefig(d / name, dpi=150, facecolor=BG, bbox_inches="tight")
    plt.close(fig)


def sequence(title, actors, steps, name, height=10.5):
    fig, ax = plt.subplots(figsize=(14, height))
    ax.set_facecolor(BG); fig.patch.set_facecolor(BG)
    xs = {a: 1.6 + i * 3.6 for i, a in enumerate(actors)}
    top, bottom = 0.0, -(len(steps) * 0.98 + 0.6)
    ax.set_xlim(-0.6, xs[actors[-1]] + 2.6); ax.set_ylim(bottom - 0.6, 1.5); ax.axis("off")
    ax.text((xs[actors[0]] + xs[actors[-1]]) / 2, 1.25, title, ha="center", color=FG, fontsize=14, fontweight="bold")
    for a, x in xs.items():
        ax.add_patch(FancyBboxPatch((x - 1.15, 0.0), 2.3, 0.7, boxstyle="round,pad=0.05", fc="#13203A", ec=CY, lw=1.4))
        ax.text(x, 0.35, a, ha="center", va="center", color=FG, fontsize=9.5, fontweight="bold")
        ax.plot([x, x], [0.0, bottom], color=GY, lw=0.8, ls="--")
    y = -0.9
    for st in steps:
        kind = st["kind"]
        if kind == "banner":
            ax.add_patch(FancyBboxPatch((-0.4, y - 0.38), xs[actors[-1]] + 2.9, 0.76, boxstyle="round,pad=0.03", fc="#1B2A4A", ec=AM, lw=1.2))
            ax.text(0.0, y, st["text"], ha="left", va="center", color=AM, fontsize=9.5, fontweight="bold")
            y -= 1.15
            continue
        x1, x2 = xs[st["src"]], xs[st["dst"]]
        color = st.get("color", CY)
        ax.annotate("", xy=(x2, y), xytext=(x1, y), arrowprops=dict(arrowstyle="->", color=color, lw=1.8))
        mid = (x1 + x2) / 2
        ax.text(mid, y + 0.14, st["label"], ha="center", va="bottom", color=color, fontsize=8.6, fontweight="bold")
        if st.get("note"):
            ax.text(mid, y - 0.14, st["note"], ha="center", va="top", color=FG, fontsize=7.8)
        y -= 1.0 if st.get("note") else 0.8
    save(fig, name)


# ---------- Figure 1: real lifecycle trace, bonsai-2:4b, Config D, run 1 ----------
d3 = json.load(open(RAW / "final_validation_3x_2026-12-02.json", encoding="utf-8"))
run = d3["models"]["bonsai-2:4b"]["D_gateway_skills"]["runs"][0]
tk = [t["prompt_tokens"] for t in run["turns"]]
steps = [
    {"kind": "banner", "text": f"INJECTION 1  |  {tk[0]} prompt tokens  |  sent to LLM: system + user task + 6 gateway tool schemas (NOT the 25 tools)"},
    {"kind": "arrow", "src": "User", "dst": "LLM", "label": "Task: check invoice INV-2026-042", "color": FG},
    {"kind": "arrow", "src": "LLM", "dst": "Gateway #36", "label": "tool_search_discover(query='invoice payment status INV-2026-042')"},
    {"kind": "arrow", "src": "Gateway #36", "dst": "LLM", "label": "5 hits + next_action", "color": GR,
     "note": "next_action: 'Call ONLY tool_search_read_skill first. Do NOT call invoke in the same turn.'"},
    {"kind": "banner", "text": f"INJECTION 2  |  {tk[1]} prompt tokens  |  history + discover result re-sent to LLM"},
    {"kind": "arrow", "src": "LLM", "dst": "Gateway #36", "label": "tool_search_read_skill(uri='mcp://skills/billing')"},
    {"kind": "arrow", "src": "Gateway #36", "dst": "LLM", "label": "skill rule + next_action", "color": GR,
     "note": "rule: pass invoice_id as INV-YYYY-NNN  |  next: call tool_search_invoke(...)"},
    {"kind": "banner", "text": f"INJECTION 3  |  {tk[2]} prompt tokens  |  history + skill text re-sent to LLM"},
    {"kind": "arrow", "src": "LLM", "dst": "Gateway #36", "label": "tool_search_invoke(billing, billing_get_invoice_status, {invoice_id})"},
    {"kind": "arrow", "src": "Gateway #36", "dst": "Target MCP", "label": "skill-read gate OK -> proxy call", "color": AM},
    {"kind": "arrow", "src": "Target MCP", "dst": "LLM", "label": "{status: PAID, amount_eur: 1240.0}", "color": GR,
     "note": "NOTE: in this benchmark the target is a deterministic stub, not a live billing server"},
    {"kind": "banner", "text": f"INJECTION 4  |  {tk[3]} prompt tokens  |  history + tool result re-sent to LLM  ->  END of cycle (no tool call)"},
    {"kind": "arrow", "src": "LLM", "dst": "User", "label": "'The payment status of INV-2026-042 is PAID (1,240.00 EUR).'", "color": FG},
]
sequence("Real trace - bonsai-2:4b, Config D (Gateway + Skills), run 1/3  [final_validation_3x_2026-12-02.json]",
         ["User", "LLM", "Gateway #36", "Target MCP"], steps, "fig_01_real_sequence_bonsai_config_d.png", 8.2)

# ---------- Figure 2: failure (baseline) vs fix (v1.3.0) on qwen2.5:1.5b, Config C ----------
base = json.load(open(RAW / "baseline_v1_raw_results_2026-12-02.json", encoding="utf-8"))["tests"]["C_gateway_6"]["turns"]
after = d3 if False else json.load(open(RAW / "v130_after_results_2026-12-02.json", encoding="utf-8"))["models"]["qwen2.5:1.5b"]["C_gateway_6"]["turns"]
fig, axes = plt.subplots(1, 2, figsize=(14, 6.2))
fig.patch.set_facecolor(BG)
panels = [
    ("BEFORE v1.3.0 - qwen2.5:1.5b, Config C: FAIL", RD, [
        f"INJ 1 ({base[0]['prompt_tokens']} tok): LLM skips discover and GUESSES",
        "  invoke(billing, 'invoice_status', {invoice_number})",
        "  Gateway: raw error (unknown tool)",
        f"INJ 2 ({base[1]['prompt_tokens']} tok): LLM gives up in plain text",
        "  -> task NOT validated (2 injections)"]),
    ("AFTER v1.3.0 - qwen2.5:1.5b, Config C: PASS", GR, [
        f"INJ 1 ({after[0]['prompt_tokens']} tok): discover('payment status')",
        "  Gateway: hit billing_get_invoice_status",
        "  + next_action: 'call invoke now, do NOT ask user'",
        f"INJ 2 ({after[1]['prompt_tokens']} tok): invoke(billing, billing_get_invoice_status,",
        "  {invoice_id: INV-2026-042}) -> PAID",
        f"INJ 3 ({after[2]['prompt_tokens']} tok): final answer 'PAID' (3 injections)"]),
]
for ax, (ttl, col, lines) in zip(axes, panels):
    ax.set_facecolor("#13203A"); ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color(col); s.set_linewidth(2)
    ax.set_title(ttl, color=col, fontsize=11, fontweight="bold")
    for i, ln in enumerate(lines):
        ax.text(0.03, 0.9 - i * 0.14, ln, transform=ax.transAxes, color=FG, fontsize=9.2, family="monospace")
save(fig, "fig_02_qwen_before_after.png")

# ---------- Figure 3: measured Injection-1 prompt tokens (tokenizer-measured) ----------
def t1(m, k):
    return d3["models"][m][k]["runs"][0]["turns"][0]["prompt_tokens"]
labels = ["bonsai-2:4b", "deepseek-chat"]
a = [t1("bonsai-2:4b", "A_classic_25"), t1("deepseek/deepseek-chat", "A_classic_25")]
c = [t1("bonsai-2:4b", "C_gateway_6"), t1("deepseek/deepseek-chat", "C_gateway_6")]
d = [t1("bonsai-2:4b", "D_gateway_skills"), t1("deepseek/deepseek-chat", "D_gateway_skills")]
fig, ax = plt.subplots(figsize=(8.5, 5)); fig.patch.set_facecolor(BG); ax.set_facecolor(BG)
w = 0.25
for off, vals, col, lab in [(-w, a, AM, "A: 25 tools"), (0, c, CY, "C: gateway (6)"), (w, d, GR, "D: gateway + skills")]:
    bars = ax.bar([i + off for i in range(2)], vals, w, color=col, label=lab)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 20, str(v), ha="center", color=FG, fontsize=9)
ax.set_xticks(range(2)); ax.set_xticklabels(labels, color=FG)
ax.set_ylabel("Prompt tokens at Injection 1 (provider-measured)", color=FG)
ax.tick_params(colors=FG)
for s in ax.spines.values():
    s.set_color(GY)
ax.set_title("Injection 1 cost on the 25-tool catalog (run 1 of final 3x campaign)", color=FG, fontsize=11)
ax.legend(facecolor="#13203A", edgecolor=GY, labelcolor=FG)
save(fig, "fig_03_injection1_tokens_measured.png")
print("diagrams written to:", [str(x) for x in OUT_DIRS])
