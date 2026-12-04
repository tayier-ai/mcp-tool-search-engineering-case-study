"""Real 411-tool / 44-server monorepo fleet benchmark: Config A (all 411 schemas) vs Config C (#36 Gateway + live stdio).
No stubs or mocks: executes real 10-code-splitter-auditor.code_splitter_ping over stdio JSON-RPC 2.0.
"""
from __future__ import annotations

import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path.cwd()
MCP36_DIR = Path(__file__).resolve().parents[2]
if str(MCP36_DIR) not in sys.path:
    sys.path.insert(0, str(MCP36_DIR))

from canal_mcp.tools_metadata import TOOLS_METADATA
from canal_sdk_cli.sdk import ToolSearchCodeModeSdk

OUT_PATH = Path(__file__).resolve().parent.parent / "raw-data" / "real_411_fleet_benchmark_rerun.json"
USER_TASK = "Check the health status of the code splitter auditor MCP server and tell me its exact status and architecture."
C_REPEATS = 3
OPENROUTER_MODELS = [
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


def ollama_up() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def sanitize_tool_name(name: str, seen: set[str]) -> str:
    clean = re.sub(r"[^a-zA-Z0-9_-]", "_", name)[:64] or "tool"
    cand = clean
    idx = 2
    while cand in seen:
        suffix = f"_{idx}"
        cand = clean[: 64 - len(suffix)] + suffix
        idx += 1
    seen.add(cand)
    return cand


def build_real_411_tools(sdk: ToolSearchCodeModeSdk) -> tuple[List[Dict[str, Any]], Dict[str, tuple[str, str]]]:
    entries = sdk.catalog_port.load_catalog()
    tools: List[Dict[str, Any]] = []
    name_map: Dict[str, tuple[str, str]] = {}
    seen: set[str] = set()
    for e in entries:
        fn_name = sanitize_tool_name(e.tool_name, seen)
        schema = dict(e.input_schema or {})
        if schema.get("type") != "object":
            schema = {"type": "object", "properties": schema.get("properties", {})}
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": fn_name,
                    "description": (e.role_summary or e.tool_name)[:512],
                    "parameters": schema,
                },
            }
        )
        name_map[fn_name] = (e.server_id, e.tool_name)
    return tools, name_map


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


def call_openrouter(model: str, api_key: str, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]]) -> Dict[str, Any]:
    payload = {"model": model, "messages": messages, "tools": tools, "temperature": 0.0}
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        return {"http_error": exc.code, "error_body": body[:600], "latency_ms": int((time.perf_counter() - t0) * 1000)}
    dt_ms = int((time.perf_counter() - t0) * 1000)
    choice = data["choices"][0]["message"]
    usage = data.get("usage", {})
    parsed_tcs = []
    for tc in choice.get("tool_calls") or []:
        raw_args = tc["function"].get("arguments", "{}")
        try:
            args_obj = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        except json.JSONDecodeError:
            args_obj = {}
        parsed_tcs.append({"id": tc["id"], "name": tc["function"]["name"], "arguments": args_obj})
    return {
        "prompt_tokens": int(usage.get("prompt_tokens", 0)),
        "eval_tokens": int(usage.get("completion_tokens", 0)),
        "latency_ms": dt_ms,
        "content": choice.get("content") or "",
        "tool_calls": parsed_tcs,
        "raw_assistant_msg": choice,
    }


def call_ollama(model: str, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]]) -> Dict[str, Any]:
    payload = {"model": model, "messages": messages, "tools": tools, "stream": False}
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return {"http_error": exc.code, "error_body": exc.read().decode("utf-8", errors="ignore")[:600], "latency_ms": int((time.perf_counter() - t0) * 1000)}
    dt_ms = int((time.perf_counter() - t0) * 1000)
    msg = data.get("message", {})
    return {
        "prompt_tokens": int(data.get("prompt_eval_count", 0)),
        "eval_tokens": int(data.get("eval_count", 0)),
        "latency_ms": dt_ms,
        "content": msg.get("content", ""),
        "tool_calls": [{"name": tc["function"]["name"], "arguments": tc["function"].get("arguments", {})} for tc in (msg.get("tool_calls") or [])],
        "raw_assistant_msg": msg,
    }


def run_config(
    provider: str,
    model: str,
    api_key: str,
    sdk: ToolSearchCodeModeSdk,
    mode: str,
    classic_tools: List[Dict[str, Any]],
    name_map: Dict[str, tuple[str, str]],
    max_turns: int = 6,
) -> Dict[str, Any]:
    if mode == "A_classic_411":
        tools = classic_tools
        sys_msg = "You have access to 411 MCP tools. Call the appropriate tool to answer the user."
    else:
        tools = gateway_tools_openai()
        sys_msg = (
            "You are connected to MCP Tool Search Gateway (#36) indexing the fleet. "
            + sdk.fleet_directory_summary()
            + ". Always call tool_search_discover first, then follow next_action to call tool_search_invoke."
        )

    messages: List[Dict[str, Any]] = [{"role": "system", "content": sys_msg}, {"role": "user", "content": USER_TASK}]
    turns_log: List[Dict[str, Any]] = []
    discover_turn: Optional[int] = None
    invoke_turn: Optional[int] = None
    real_ping_ok = False
    http_error: Optional[Dict[str, Any]] = None

    for turn_idx in range(1, max_turns + 1):
        res = call_ollama(model, messages, tools) if provider == "ollama" else call_openrouter(model, api_key, messages, tools)
        if "http_error" in res:
            http_error = res
            break
        turn_rec: Dict[str, Any] = {
            "turn": turn_idx,
            "prompt_tokens": res["prompt_tokens"],
            "eval_tokens": res["eval_tokens"],
            "latency_ms": res["latency_ms"],
            "tool_calls": res["tool_calls"],
            "content": res["content"],
            "tool_responses": [],
        }
        turns_log.append(turn_rec)
        messages.append(res["raw_assistant_msg"])
        if not res["tool_calls"]:
            break

        for tc in res["tool_calls"]:
            tname = tc["name"]
            targs = tc["arguments"] if isinstance(tc["arguments"], dict) else {}
            if mode == "A_classic_411":
                srv_id, real_tname = name_map.get(tname, ("", tname))
                if srv_id == "10-code-splitter-auditor" and real_tname == "code_splitter_ping":
                    out = sdk.invoke_tool(srv_id, real_tname, dict(targs))
                    if isinstance(out, dict) and out.get("status") == "HEALTHY":
                        invoke_turn = turn_idx
                        real_ping_ok = True
                else:
                    out = {"error": f"Wrong tool chosen in 411-tool catalog: {srv_id}.{real_tname}"}
            else:
                if tname == "tool_search_discover":
                    discover_turn = discover_turn or turn_idx
                    dres = sdk.search_tools(
                        query=str(targs.get("query", "")),
                        limit=int(targs.get("limit", 5)),
                        server_filter=targs.get("server_filter") or None,
                    )
                    # Compact payload (same shape used in #36 gateway)
                    out = {
                        "total_indexed_tools": dres["total_indexed_tools"],
                        "total_indexed_servers": dres["total_indexed_servers"],
                        "matched_count": dres["matched_count"],
                        "next_action": dres["next_action"],
                        "hits": [
                            {
                                "server_id": h["server_id"],
                                "tool_name": h["tool_name"],
                                "role_summary": h["role_summary"],
                                "required_args": list((h.get("input_schema") or {}).get("required") or []),
                            }
                            for h in dres["hits"]
                        ],
                    }
                elif tname == "tool_search_read_skill":
                    uri = str(targs.get("uri") or targs.get("skill_uri") or "")
                    out = sdk.read_skill(uri)
                elif tname == "tool_search_inspect_workflow":
                    out = sdk.inspect_workflow(str(targs.get("target", "")))
                elif tname == "tool_search_invoke":
                    srv = str(targs.get("server_id", ""))
                    tn = str(targs.get("tool_name", ""))
                    # Enforce read-only safety in automated benchmark: only ping/list tools
                    if tn == "code_splitter_ping":
                        out = sdk.invoke_tool(srv, tn, dict(targs.get("arguments") or {}))
                        if isinstance(out, dict) and out.get("status") == "HEALTHY":
                            invoke_turn = turn_idx
                            real_ping_ok = True
                    else:
                        out = sdk._invoke_uc._suggest_recovery(srv, tn)
                else:
                    out = {"error": f"Unexpected gateway tool {tname}"}

            turn_rec["tool_responses"].append({"tool": tname, "output": out})
            if provider == "ollama":
                messages.append({"role": "tool", "content": json.dumps(out, ensure_ascii=False)})
            else:
                messages.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(out, ensure_ascii=False)})

    final_content = turns_log[-1]["content"] if turns_log else ""
    answer_ok = ("HEALTHY" in final_content.upper()) and real_ping_ok
    seq_ok = (invoke_turn is not None) if mode == "A_classic_411" else (discover_turn is not None and invoke_turn is not None and discover_turn < invoke_turn)
    return {
        "mode": mode,
        "http_error": http_error,
        "injections_count": len(turns_log),
        "cum_prompt": sum(t["prompt_tokens"] for t in turns_log),
        "cum_eval": sum(t["eval_tokens"] for t in turns_log),
        "total_ms": sum(t["latency_ms"] for t in turns_log),
        "discover_turn": discover_turn,
        "invoke_turn": invoke_turn,
        "real_ping_ok": real_ping_ok,
        "sequence_ok": seq_ok,
        "valid": bool(answer_ok and seq_ok and not http_error),
        "turns": turns_log,
    }


def main() -> None:
    api_key = load_openrouter_key()
    sdk = ToolSearchCodeModeSdk(repo_root=ROOT)
    classic_tools, name_map = build_real_411_tools(sdk)
    gw_tools = gateway_tools_openai()

    classic_bytes = len(json.dumps(classic_tools, ensure_ascii=False).encode("utf-8"))
    gw_bytes = len(json.dumps(gw_tools, ensure_ascii=False).encode("utf-8"))

    print(f"Real fleet: {len(sdk.catalog_port.list_server_ids())} servers, {len(classic_tools)} tools")
    print(f"Payload bytes: A_classic_411={classic_bytes} (~{classic_bytes//4} tok) vs C_gateway_6={gw_bytes} (~{gw_bytes//4} tok)")

    only_c = "--only-c" in sys.argv
    if only_c and OUT_PATH.exists():
        report = json.loads(OUT_PATH.read_text(encoding="utf-8"))
    else:
        report = {
            "version": "v1.3.0-real-411-fleet",
            "fleet": {
                "servers": len(sdk.catalog_port.list_server_ids()),
                "tools": len(classic_tools),
                "classic_411_bytes": classic_bytes,
                "gateway_6_bytes": gw_bytes,
            },
            "models": {},
        }

    targets = [("openrouter", m) for m in OPENROUTER_MODELS]
    if ollama_up():
        targets.append(("ollama", "bonsai-2:4b"))
    else:
        print("NOTE: Ollama daemon offline, skipping local bonsai-2:4b in this run.")

    for provider, model in targets:
        report["models"].setdefault(model, {"A_classic_411": [], "C_gateway_6": []})
        if not only_c:
            res_a = run_config(provider, model, api_key, sdk, "A_classic_411", classic_tools, name_map)
            report["models"][model]["A_classic_411"] = [res_a]
            print(f"[{model} | A_classic_411 | 1/1] err={bool(res_a['http_error'])} inj={res_a['injections_count']} prompt={res_a['cum_prompt']} ms={res_a['total_ms']} valid={res_a['valid']}", flush=True)
            if res_a["http_error"]:
                print("   A http_error:", res_a["http_error"], flush=True)

        report["models"][model]["C_gateway_6"] = []
        for idx in range(1, C_REPEATS + 1):
            res_c = run_config(provider, model, api_key, sdk, "C_gateway_6", classic_tools, name_map)
            report["models"][model]["C_gateway_6"].append(res_c)
            print(f"[{model} | C_gateway_6 | {idx}/{C_REPEATS}] inj={res_c['injections_count']} prompt={res_c['cum_prompt']} ms={res_c['total_ms']} valid={res_c['valid']}", flush=True)

    OUT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved -> {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
