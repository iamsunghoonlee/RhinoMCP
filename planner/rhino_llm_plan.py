# rhino_llm_plan.py — JSON-only planner + direct MCP executor (SSE)
import sys, asyncio, json, re

if sys.platform.startswith("win"):
    import asyncio as _a; _a.set_event_loop_policy(_a.WindowsSelectorEventLoopPolicy())

from ollama import Client as OllamaClient
from llama_index.tools.mcp import BasicMCPClient

MODEL = "llama3.1"                      # change if you pulled a different model
OLLAMA_HOST = "http://127.0.0.1:11434"  # change if you run ollama on another port
MCP_URL = "http://127.0.0.1:8000/sse"   # must match your server banner (SSE)

import argparse, json

# SYS = (
#   "You are a planner that outputs ONLY JSON and nothing else.\n"
#   "Available tools and their args:\n"
# #   "  - doc_new(args:{})\n"
# #   "  - create_box(args:{width:int, depth:int, height:int, layer?:str})\n"
# #   "  - create_sphere(args:{x?:float, y?:float, z?:float, radius:float, layer?:str})\n"
# #   "  - add_layer(args:{name:str})\n"
# #   "  - list_layers(args:{})\n"
# #   "  - doc_stats(args:{})\n"
# #   "  - save_3dm(args:{path?:str})\n\n"
  
#   "  - health(args:{})\n"
#   "  - loft_demo(args:{width:float, depth:float, z0:float, z1:float})\n"
#   "  - boolean_union_selected(args:{})\n\n"
  
#   "Return strictly one JSON object with this schema and nothing else:\n"
#   '{ "steps": [ { "tool": "<one of the tool names above>", "args": { } }, ... ] }\n'
#   "No explanations, no code fences, no trailing text."
# )

# # Helper
# def _json_only(txt: str):
#     # First try strict parse
#     try:
#         return json.loads(txt)
#     except Exception:
#         # Fall back: pull the first {...} or [...] block
#         m = re.search(r'(\{.*\}|\[.*\])', txt, flags=re.S)
#         if not m:
#             raise
#         return json.loads(m.group(1))

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("prompt", nargs="*", help="User request")
    p.add_argument("--mcp-url", default="http://127.0.0.1:8000/sse")
    p.add_argument("--model", default="llama3.1")
    p.add_argument("--ollama-host", default="http://127.0.0.1:11434")
    return p.parse_args()

ALLOWED_TOOLS = [
    'health(args:{})',
    'loft_demo(args:{width:float, depth:float, z0:float, z1:float})',
    'boolean_union_selected(args:{})'
]

def build_sys():
    lines = [
        "You are a planning assistant. You must output STRICT JSON and nothing else.",
        "Available tools (use exactly these names and args):",
    ]
    lines.extend([f"  - {t}" for t in ALLOWED_TOOLS])
    lines += [
        "",
        "Return exactly one JSON object with schema:",
        '{ "steps": [ { "tool": "<one of: health | loft_demo | boolean_union_selected>", "args": { } } ] }',
        "No explanations. No code fences. No extra keys. No text before/after JSON.",
        "If the user asks for a status check, plan `health` with empty args.",
        "If the user asks to create a loft, plan `loft_demo` with numeric args.",
        "If the user asks to union selection, plan `boolean_union_selected` with empty args."
    ]
    return "\n".join(lines)

def _json_only(txt: str) -> dict:
    txt = txt.strip()
    # be forgiving: try to find the first { ... } block
    if not txt.startswith("{"):
        i = txt.find("{")
        j = txt.rfind("}")
        if i != -1 and j != -1 and j > i:
            txt = txt[i:j+1]
    return json.loads(txt)



# Planner Call
# def plan(user: str) -> dict:
#     oc = OllamaClient(host=OLLAMA_HOST)
#     # format="json" asks Ollama to return valid JSON only
#     r = oc.chat(
#         model=MODEL,
#         messages=[{"role": "system", "content": SYS},
#                   {"role": "user", "content": user}],
#         format="json",
#         options={"temperature": 0}
#     )
#     txt = r["message"]["content"].strip()
#     return _json_only(txt)

def plan(user: str, model: str, ollama_host: str, sys_prompt: str) -> dict:
    # Use your existing Ollama client; here’s a generic shape:
    oc = OllamaClient(host=ollama_host)
    r = oc.chat(
        model=model,
        messages=[{"role":"system","content": sys_prompt},
                  {"role":"user","content": user}],
        format="json",            # forces JSON output when supported
        options={"temperature": 0}
    )
    txt = r["message"]["content"]
    return _json_only(txt)



# MCP tool call helper
async def _call_tool(client: BasicMCPClient, name: str, payload: dict):
    result = await client.call_tool(name, payload)
    # Normalize text content from MCP response
    parts = []
    for c in getattr(result, "content", []) or []:
        parts.append(getattr(c, "text", str(c)))
    return "\n".join(parts) if parts else str(result)


# Executor - Show steps of the tool query and execution
async def exec_steps(steps: list[str]):
    client = BasicMCPClient(MCP_URL)
    await client.list_tools()  # initialize session
    outputs = []
    for step in steps:
        tool = step.get("tool")
        args = step.get("args", {}) or {}
        out = await _call_tool(client, tool, args)
        # outputs.append(f"[{tool}] {out}".strip())
        outputs.append(f"[{tool}]".strip())
    return "\n".join(outputs)


# async def main():
#     user = " ".join(sys.argv[1:]) or \
#         "start a new document, make a 10x20x30 box on layer Massing, then save and return the path"

#     plan_obj = plan(user)
#     steps = plan_obj.get("steps")
#     if steps is None:
#         # allow single-step JSON like {"tool": "...", "args": {...}}
#         if isinstance(plan_obj, dict) and "tool" in plan_obj:
#             steps = [plan_obj]
#         else:
#             raise ValueError(f"Planner returned unexpected JSON: {plan_obj}")

#     print("Plan:", steps)
#     result = await exec_steps(steps)
#     print("\nResult:\n" + result)

def main():
    args = parse_args()

    # User text (default to a health check if empty)
    user = " ".join(args.prompt).strip() or "health"

    # Fast-path the most common ping
    if user.lower() in ("health", "status", "ping"):
        plan_obj = {"steps": [{"tool": "health", "args": {}}]}
    else:
        sys_prompt = build_sys()                # <- only advertises: health, loft_demo, boolean_union_selected
        plan_obj = plan(user, args.model, args.ollama_host, sys_prompt)

    # Defensive parse
    steps = plan_obj.get("steps", [])
    if not isinstance(steps, list) or not steps:
        print("Plan: []")
        print("Result:\n[no steps to run]")
        return

    print("Plan:", steps)

    # ---- Execute the plan against MCP ----
    # Expect either a BasicMCPClient with exec_steps(...) OR call_tool(...)
    import asyncio

    async def _run():
        # Create client bound to your MCP proxy (SSE endpoint)
        client = BasicMCPClient(args.mcp_url)

        # Prefer a batch API if your client has it
        if hasattr(client, "exec_steps"):
            results = await client.exec_steps(steps)
            print("\nResult:")
            print(results)
            await client.close()
            return

        # Fallback: call tools one-by-one if your client exposes call_tool(...)
        results = []
        for st in steps:
            tool = st.get("tool")
            tool_args = st.get("args", {}) or {}
            res = await client.call_tool(tool, tool_args)
            results.append({"tool": tool, "result": res})
            print("\nResult:")
            print(res)
        if hasattr(client, "close"):
            await client.close()

    try:
        asyncio.run(_run())
    except RuntimeError as e:
        # In case something already set an event loop (rare), use a nested policy
        try:
            import nest_asyncio
            nest_asyncio.apply()
            loop = asyncio.get_event_loop()
            loop.run_until_complete(_run())
        except Exception:
            raise

if __name__ == "__main__":
    main()
