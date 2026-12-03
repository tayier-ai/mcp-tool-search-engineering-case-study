"""Cross-provider latest small-model + temperature benchmark on OpenRouter.
Tests:
  - openai/gpt-5.4-nano
  - anthropic/claude-haiku-5.5
  - google/gemini-3.8-flash
Matrix:
  - T=0.0: A_classic_25, C_gateway_6, D_gateway_skills (3 repeats each)
  - T=0.7: C_gateway_6, D_gateway_skills (3 repeats each)
NOTE: Target MCP tool server is a deterministic stub (BenchProxy); LLM calls are real.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
import urllib.error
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

OUT_PATH = Path(__file__).resolve().parent.parent / "raw-results" / "openrouter_small_models_temp_rerun.json"
USER_TASK = "Check the payment status of invoice INV-2026-042 and tell me the exact status."
REPEATS = 3
MODELS = [
    "openai/gpt-5.4-nano",
    "anthropic/claude-haiku-5.5",
    "google/gemini-3.8-flash",
]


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


def call_openrouter(
    model: str,
    api_key: str,
    messages: List[Dict[str, Any]],
    tools: List[Dict[str, Any]],
    temperature: float,
) -> Dict[str, Any]:
    payload = {"model": model, "messages": messages, "tools": tools, "temperature": temperature}
    last_err = None
    for attempt in range(3):
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            dt_ms = int((time.perf_counter() - t0) * 1000)
            choice = data["choices"][0]["message"]
            usage = data.get("usage", {})
            parsed_tcs = []
            for tc in choice.get("tool_calls") or []:
                raw_args = tc["function"].get("arguments", "{}")
                try:
                    args_obj = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except json.JSONDecodeError:
                    args_obj = {"_raw_parse_error": raw_args}
                parsed_tcs.append({"id": tc["id"], "name": tc["function"]["name"], "arguments": args_obj})
            return {
                "prompt_tokens": int(usage.get("prompt_tokens", 0)),
                "eval_tokens": int(usage.get("completion_tokens", 0)),
                "latency_ms": dt_ms,
                "content": choice.get("content") or "",
                "tool_calls": parsed_tcs,
                "raw_assistant_msg": choice,
            }
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            last_err = str(exc)
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"OpenRouter call failed for {model}: {last_err}")


def run_single(model: str, api_key: str, mode: str, temperature: float, max_turns: int = 6) -> Dict[str, Any]:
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
            "When a skill_uri is present, call ONLY tool_search_read_skill(uri) first and wait for its result before calling tool_search_invoke."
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
    recovery_count = 0
    skill_gate_blocked_count = 0

    for turn_idx in range(1, max_turns + 1):
        res = call_openrouter(model, api_key, messages, tools, temperature)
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
            targs = tc["arguments"] if isinstance(tc["arguments"], dict) else {}

            if mode == "A_classic_25":
                if tname == "billing_get_invoice_status":
                    invoke_turn = turn_idx
                    out = proxy.call_tool("billing", "billing_get_invoice_status", dict(targs))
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
                    if isinstance(out, dict):
                        if out.get("status") == "TOOL_NOT_FOUND_RECOVERY":
                            recovery_count += 1
                        elif out.get("status") == "SKILL_READ_REQUIRED":
                            skill_gate_blocked_count += 1
                        elif out.get("status") == "PAID":
                            invoke_turn = turn_idx
                else:
                    out = {"error": f"Unexpected tool {tname}"}

            turn_record["tool_responses"].append({"tool": tname, "output": out})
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
        "temperature": temperature,
        "injections_count": len(turns_log),
        "tool_calls_count": tool_calls_count,
        "recovery_count": recovery_count,
        "skill_gate_blocked_count": skill_gate_blocked_count,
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
        "answer_ok_count": sum(1 for r in runs if r["answer_ok"]),
        "sequence_pass_count": sum(1 for r in runs if r["sequence_ok"]),
        "recovery_triggers": sum(r["recovery_count"] for r in runs),
        "skill_gate_blocks": sum(r["skill_gate_blocked_count"] for r in runs),
        "avg_injections": round(statistics.mean(r["injections_count"] for r in runs), 2),
        "avg_cum_prompt": round(statistics.mean(r["cum_prompt"] for r in runs), 1),
        "avg_cum_eval": round(statistics.mean(r["cum_eval"] for r in runs), 1),
        "avg_ms": round(statistics.mean(r["total_ms"] for r in runs), 1),
        "turn1_prompts": [r["turns"][0]["prompt_tokens"] for r in runs if r["turns"]],
    }


def main() -> None:
    api_key = load_openrouter_key()
    if not api_key:
        raise RuntimeError("Missing OPENROUTER_API_KEY")
    matrix = [
        ("A_classic_25", 0.0),
        ("C_gateway_6", 0.0),
        ("D_gateway_skills", 0.0),
        ("C_gateway_6", 0.7),
        ("D_gateway_skills", 0.7),
    ]
    report: Dict[str, Any] = {"version": "v1.3.0-openrouter-small-temp", "repeats": REPEATS, "task": USER_TASK, "models": {}}

    for model in MODELS:
        report["models"][model] = {}
        for mode, temp in matrix:
            cell_key = f"{mode}_T{str(temp).replace('.', '_')}"
            runs: List[Dict[str, Any]] = []
            for idx in range(1, REPEATS + 1):
                try:
                    r = run_single(model, api_key, mode, temp)
                except Exception as exc:
                    r = {
                        "temperature": temp,
                        "error": str(exc),
                        "injections_count": 0,
                        "tool_calls_count": 0,
                        "recovery_count": 0,
                        "skill_gate_blocked_count": 0,
                        "cum_prompt": 0,
                        "cum_eval": 0,
                        "total_ms": 0,
                        "discover_turn": None,
                        "read_skill_turn": None,
                        "invoke_turn": None,
                        "sequence_ok": False,
                        "answer_ok": False,
                        "valid": False,
                        "turns": [],
                    }
                runs.append(r)
                print(
                    f"[{model} | {cell_key} | {idx}/{REPEATS}] "
                    f"inj={r['injections_count']} prompt={r['cum_prompt']} ms={r['total_ms']} "
                    f"turns=({r['discover_turn']},{r['read_skill_turn']},{r['invoke_turn']}) "
                    f"seq={r['sequence_ok']} valid={r['valid']}",
                    flush=True,
                )
            report["models"][model][cell_key] = {"summary": summarize_runs(runs), "runs": runs}

    OUT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved -> {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
