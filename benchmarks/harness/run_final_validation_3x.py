"""Benchmark harness. Run from the repo root:
    python benchmarks/harness/run_final_validation_3x.py [--only-d]
NOTE: the target MCP server is a deterministic STUB (BenchProxy); LLM calls (Ollama / OpenRouter) are real.
Requires Ollama with bonsai-2:4b and OPENROUTER_API_KEY in .env or the environment.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

ROOT = Path.cwd()
MCP36_DIR = ROOT if (ROOT / "canal_mcp").exists() else ROOT / "outils_internes" / "36_tool_search_codemode_mcp"
if str(MCP36_DIR) not in sys.path:
    sys.path.insert(0, str(MCP36_DIR))

from canal_mcp.tools_metadata import TOOLS_METADATA
from core.application.discover_tools_usecase import DiscoverToolsUseCase
from core.application.invoke_mcp_tool_usecase import InvokeMcpToolUseCase
from core.domain.entities import IndexedToolEntry

OUT_PATH = Path(__file__).resolve().parent.parent / "raw-results" / "final_validation_3x_rerun.json"
USER_TASK = "Check the payment status of invoice INV-2026-042 and tell me the exact status."
REPEATS = 3


def load_openrouter_key() -> str:
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("OPENROUTER_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return os.environ.get("OPENROUTER_API_KEY", "")


class BenchCatalog:
    def __init__(self, with_skills: bool = False):
        self.with_skills = with_skills
        self._entries = self._build_entries()

    def _build_entries(self) -> List[IndexedToolEntry]:
        entries = [
            IndexedToolEntry(
                server_id="billing",
                server_dir="billing",
                tool_name="billing_get_invoice_status",
                role_summary="Check the payment status (PAID, PENDING, OVERDUE) of a customer invoice.",
                input_schema={
                    "type": "object",
                    "properties": {"invoice_id": {"type": "string", "description": "Invoice ID (e.g. INV-2026-042)"}},
                    "required": ["invoice_id"],
                },
                skill_uri="mcp://skills/billing" if self.with_skills else "",
                global_skill_uri="mcp://skills/global" if self.with_skills else "",
            ),
            IndexedToolEntry(
                server_id="billing",
                server_dir="billing",
                tool_name="billing_create_invoice",
                role_summary="Create a new customer invoice.",
                input_schema={"type": "object", "properties": {"customer_id": {"type": "string"}}, "required": ["customer_id"]},
            ),
            IndexedToolEntry(
                server_id="crm",
                server_dir="crm",
                tool_name="crm_get_customer",
                role_summary="Retrieve customer profile details.",
                input_schema={"type": "object", "properties": {"customer_id": {"type": "string"}}, "required": ["customer_id"]},
            ),
        ]
        for idx in range(1, 23):
            entries.append(
                IndexedToolEntry(
                    server_id=f"erp_{idx % 5}",
                    server_dir=f"erp_{idx % 5}",
                    tool_name=f"erp_catalog_op_{idx}",
                    role_summary=f"Auxiliary ERP operation #{idx} for inventory and logistics.",
                    input_schema={"type": "object", "properties": {"item_id": {"type": "string"}}, "required": ["item_id"]},
                )
            )
        return entries

    def load_catalog(self, force_refresh: bool = False) -> List[IndexedToolEntry]:
        return self._entries

    def list_server_ids(self) -> List[str]:
        return sorted({e.server_id for e in self._entries})

    def get_server_config(self, server_id: str) -> Dict[str, Any]:
        if server_id not in self.list_server_ids():
            raise KeyError(server_id)
        return {"command": "python", "args": ["-m", server_id]}


class BenchProxy:
    def call_tool(self, server_id: str, tool_name: str, arguments: Dict[str, Any], timeout_sec: int = 120) -> Dict[str, Any]:
        if server_id == "billing" and tool_name == "billing_get_invoice_status":
            inv = arguments.get("invoice_id", "")
            if inv == "INV-2026-042":
                return {"invoice_id": "INV-2026-042", "status": "PAID", "amount_eur": 1240.00}
            return {"error": f"Invoice {inv} not found"}
        return {"error": f"Stub proxy: unexpected {server_id}.{tool_name}"}


def classic_tools_openai(catalog: BenchCatalog) -> List[Dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": e.tool_name,
                "description": e.role_summary,
                "parameters": e.input_schema,
            },
        }
        for e in catalog.load_catalog()
    ]


def gateway_tools_openai() -> List[Dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["inputSchema"],
            },
        }
        for t in TOOLS_METADATA
    ]


def call_ollama(model: str, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]]) -> Dict[str, Any]:
    payload = {"model": model, "messages": messages, "tools": tools, "stream": False}
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=240) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    dt_ms = int((time.perf_counter() - t0) * 1000)
    msg = data.get("message", {})
    return {
        "prompt_tokens": int(data.get("prompt_eval_count", 0)),
        "eval_tokens": int(data.get("eval_count", 0)),
        "latency_ms": dt_ms,
        "content": msg.get("content", ""),
        "tool_calls": [
            {"name": tc["function"]["name"], "arguments": tc["function"].get("arguments", {})}
            for tc in (msg.get("tool_calls") or [])
        ],
        "raw_assistant_msg": msg,
    }


def call_openrouter(model: str, api_key: str, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]]) -> Dict[str, Any]:
    payload = {"model": model, "messages": messages, "tools": tools, "temperature": 0.0}
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    dt_ms = int((time.perf_counter() - t0) * 1000)
    choice = data["choices"][0]["message"]
    usage = data.get("usage", {})
    parsed_tcs = []
    for tc in choice.get("tool_calls") or []:
        raw_args = tc["function"].get("arguments", "{}")
        args_obj = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        parsed_tcs.append({"id": tc["id"], "name": tc["function"]["name"], "arguments": args_obj})
    return {
        "prompt_tokens": int(usage.get("prompt_tokens", 0)),
        "eval_tokens": int(usage.get("completion_tokens", 0)),
        "latency_ms": dt_ms,
        "content": choice.get("content") or "",
        "tool_calls": parsed_tcs,
        "raw_assistant_msg": choice,
    }


def run_single(provider: str, model: str, api_key: str, mode: str, max_turns: int = 6) -> Dict[str, Any]:
    with_skills = mode == "D_gateway_skills"
    catalog = BenchCatalog(with_skills=with_skills)
    proxy = BenchProxy()
    discover_uc = DiscoverToolsUseCase(catalog)
    read_skills: Optional[Set[str]] = set() if with_skills else None
    invoke_uc = InvokeMcpToolUseCase(catalog, proxy, discover_uc=discover_uc, read_skills=read_skills)

    if mode == "A_classic_25":
        tools = classic_tools_openai(catalog)
        sys_msg = "You are an assistant with 25 direct MCP tools. Call the appropriate tool to answer the user's request."
    elif mode == "C_gateway_6":
        tools = gateway_tools_openai()
        sys_msg = (
            "You are an assistant connected to an MCP Tool Search Gateway (6 meta-tools). "
            "Always start with tool_search_discover, follow next_action instructions strictly, "
            "and never ask the user for values already present in their request."
        )
    else:
        tools = gateway_tools_openai()
        sys_msg = (
            "You are an assistant connected to an MCP Tool Search Gateway (6 meta-tools). "
            "Always start with tool_search_discover, follow next_action instructions strictly. "
            "When a skill_uri is present, call ONLY tool_search_read_skill(skill_uri) first and wait for its result before calling tool_search_invoke."
        )

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": sys_msg},
        {"role": "user", "content": USER_TASK},
    ]
    turns_log: List[Dict[str, Any]] = []
    discover_turn: Optional[int] = None
    read_skill_turn: Optional[int] = None
    invoke_turn: Optional[int] = None
    tool_calls_count = 0

    for turn_idx in range(1, max_turns + 1):
        res = call_ollama(model, messages, tools) if provider == "ollama" else call_openrouter(model, api_key, messages, tools)
        turn_record: Dict[str, Any] = {
            "turn": turn_idx,
            "prompt_tokens": res["prompt_tokens"],
            "eval_tokens": res["eval_tokens"],
            "latency_ms": res["latency_ms"],
            "tool_calls": res["tool_calls"],
            "content": res["content"],
            "tool_responses": [],
        }
        turns_log.append(turn_record)
        messages.append(res["raw_assistant_msg"])

        if not res["tool_calls"]:
            break

        for tc in res["tool_calls"]:
            tool_calls_count += 1
            tname = tc["name"]
            targs = tc["arguments"]

            if mode == "A_classic_25":
                if tname == "billing_get_invoice_status":
                    invoke_turn = turn_idx
                    out = proxy.call_tool("billing", "billing_get_invoice_status", dict(targs or {}))
                else:
                    out = {"error": f"Unexpected tool {tname}"}
            else:
                if tname == "tool_search_discover":
                    discover_turn = discover_turn or turn_idx
                    dres = discover_uc.execute(
                        query=str(targs.get("query", "")),
                        limit=int(targs.get("limit", 5)),
                        server_filter=str(targs.get("server_filter", "")),
                    )
                    out = {
                        "query": dres.query,
                        "total_indexed_tools": dres.total_indexed_tools,
                        "matched_count": dres.matched_count,
                        "next_action": dres.next_action,
                        "hits": [
                            {
                                "server_id": h.server_id,
                                "tool_name": h.tool_name,
                                "role_summary": h.role_summary,
                                "required_args": list((h.input_schema or {}).get("required") or []),
                                "skill_uri": h.skill_uri,
                            }
                            for h in dres.hits
                        ],
                    }
                elif tname == "tool_search_read_skill":
                    read_skill_turn = read_skill_turn or turn_idx
                    uri = str(targs.get("uri") or targs.get("skill_uri") or "")
                    if read_skills is not None and uri:
                        read_skills.add(uri)
                    out = {
                        "uri": uri,
                        "rule": "Always pass invoice_id (exact format INV-YYYY-NNN) to billing.billing_get_invoice_status via tool_search_invoke.",
                        "next_action": "Now call tool_search_invoke(server_id='billing', tool_name='billing_get_invoice_status', arguments={'invoice_id': 'INV-2026-042'}).",
                    }
                elif tname == "tool_search_invoke":
                    out = invoke_uc.execute(
                        server_id=str(targs.get("server_id", "")),
                        tool_name=str(targs.get("tool_name", "")),
                        arguments=dict(targs.get("arguments") or {}),
                    )
                    if isinstance(out, dict) and out.get("status") == "PAID":
                        invoke_turn = turn_idx
                else:
                    out = {"error": f"Unexpected tool {tname}"}

            turn_record["tool_responses"].append({"tool": tname, "output": out})
            if provider == "ollama":
                messages.append({"role": "tool", "content": json.dumps(out, ensure_ascii=False)})
            else:
                messages.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(out, ensure_ascii=False)})

    final_content = turns_log[-1]["content"] if turns_log else ""
    answer_ok = "PAID" in final_content.upper()
    if mode == "A_classic_25":
        sequence_ok = invoke_turn is not None
    elif mode == "C_gateway_6":
        sequence_ok = (discover_turn is not None) and (invoke_turn is not None) and (discover_turn < invoke_turn)
    else:
        sequence_ok = (
            (discover_turn is not None)
            and (read_skill_turn is not None)
            and (invoke_turn is not None)
            and (discover_turn < read_skill_turn < invoke_turn)
        )

    return {
        "injections_count": len(turns_log),
        "tool_calls_count": tool_calls_count,
        "cum_prompt": sum(t["prompt_tokens"] for t in turns_log),
        "cum_eval": sum(t["eval_tokens"] for t in turns_log),
        "total_ms": sum(t["latency_ms"] for t in turns_log),
        "discover_turn": discover_turn,
        "read_skill_turn": read_skill_turn,
        "invoke_turn": invoke_turn,
        "sequence_ok": sequence_ok,
        "answer_ok": answer_ok,
        "valid": bool(answer_ok and sequence_ok),
        "turns": turns_log,
    }


def summarize_runs(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "runs_count": len(runs),
        "pass_count": sum(1 for r in runs if r["valid"]),
        "sequence_pass_count": sum(1 for r in runs if r["sequence_ok"]),
        "avg_injections": round(statistics.mean(r["injections_count"] for r in runs), 2),
        "avg_tool_calls": round(statistics.mean(r["tool_calls_count"] for r in runs), 2),
        "avg_cum_prompt": round(statistics.mean(r["cum_prompt"] for r in runs), 1),
        "avg_cum_eval": round(statistics.mean(r["cum_eval"] for r in runs), 1),
        "avg_ms": round(statistics.mean(r["total_ms"] for r in runs), 1),
        "min_ms": min(r["total_ms"] for r in runs),
        "max_ms": max(r["total_ms"] for r in runs),
    }


def main() -> None:
    api_key = load_openrouter_key()
    only_d = "--only-d" in sys.argv
    if only_d and OUT_PATH.exists():
        report = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        modes = ["D_gateway_skills"]
    else:
        report = {"version": "v1.3.0-final", "repeats": REPEATS, "task": USER_TASK, "models": {}}
        modes = ["A_classic_25", "C_gateway_6", "D_gateway_skills"]

    for provider, model in [
        ("ollama", "bonsai-2:4b"),
        ("openrouter", "deepseek/deepseek-chat"),
    ]:
        report["models"].setdefault(model, {})
        for mode in modes:
            runs: List[Dict[str, Any]] = []
            for idx in range(1, REPEATS + 1):
                r = run_single(provider, model, api_key, mode)
                runs.append(r)
                print(
                    f"[{model} | {mode} | run {idx}/{REPEATS}] "
                    f"inj={r['injections_count']} prompt={r['cum_prompt']} ms={r['total_ms']} "
                    f"turns=({r['discover_turn']},{r['read_skill_turn']},{r['invoke_turn']}) "
                    f"seq={r['sequence_ok']} valid={r['valid']}"
                )
            report["models"][model][mode] = {"summary": summarize_runs(runs), "runs": runs}

    OUT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved -> {OUT_PATH}")


if __name__ == "__main__":
    main()
