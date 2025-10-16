# mcp/rhino_mcp_host.py
# Works with fastmcp 2.12.4 and keeps your CLI happy.
# - Exposes HTTP endpoints your CLI expects:
#     GET  /tools
#     POST /call/<tool_name>
# - Also tries to register the same tools into a FastMCP v2 host so MCP-native clients can connect.

from typing import Any, Dict, List
import threading
import requests
import uvicorn

from fastapi import FastAPI, Body
from fastapi.responses import JSONResponse

# ---- Point this at your Rhino server (health was OK on 8000/8001) ----
RHINO_SERVER = "http://127.0.0.1:8002"

# ---- Tool specs (single source of truth) ----
TOOLS_SPEC: List[Dict[str, Any]] = [
    {
        "name": "create_box",
        "description": "Create an axis-aligned box at origin with x,y,z sizes (model units).",
        "parameters": [
            {"name": "x", "type": "number", "description": "X size"},
            {"name": "y", "type": "number", "description": "Y size"},
            {"name": "z", "type": "number", "description": "Z size"},
        ],
        "endpoint": "/tools/create_box",
    },
    {
        "name": "boolean_union_selected",
        "description": "Boolean-union all currently selected Breps in the active Rhino doc.",
        "parameters": [],
        "endpoint": "/tools/boolean_union_selected",
    },
]

# ---------------------- Minimal HTTP host for your CLI ----------------------

app = FastAPI(title="Rhino MCP Host (HTTP shim + FastMCP v2)")

def post_json(path: str, payload: dict | None = None, timeout: int = 60):
    try:
        r = requests.post(f"{RHINO_SERVER}{path}", json=payload or {}, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except requests.HTTPError as e:
        return {"ok": False, "error": f"HTTP {e.response.status_code}: {e.response.text}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

@app.get("/tools")
def list_tools():
    # Your CLI reads this
    return JSONResponse([
        {
            "name": spec["name"],
            "description": spec.get("description", ""),
            "parameters": spec.get("parameters", []),
        }
        for spec in TOOLS_SPEC
    ])

@app.post("/call/{tool_name}")
def call_tool(tool_name: str, payload: dict = Body(default={})):
    spec = next((s for s in TOOLS_SPEC if s["name"] == tool_name), None)
    if not spec:
        return JSONResponse({"ok": False, "error": f"Unknown tool '{tool_name}'"}, status_code=404)

    # narrow payload keys to declared params (lenient if no params)
    declared = {p["name"] for p in spec.get("parameters", [])}
    narrowed = {k: v for k, v in (payload or {}).items()} if not declared else {k: v for k, v in (payload or {}).items() if k in declared}

    return JSONResponse(post_json(spec["endpoint"], narrowed))

# ---------------------- FastMCP 2.12.4 registration (best-effort) ----------------------

def try_start_fastmcp_native():
    """
    Register the same tools with fastmcp 2.12.4 so MCP-native clients can connect.
    This runs in a background thread; if anything fails, we log and keep HTTP shim alive.
    """
    try:
        from fastmcp.server import FastMCP

        # --- Construct FastMCP with a flexible signature ---
        host = None
        for ctor_args in (
            {"name": "rhino", "description": "Rhino geometry tools via HTTP"},
            {"name": "rhino"},             # no description
            {"title": "rhino"},            # some builds use 'title'
            {},                             # as a last resort
        ):
            try:
                host = FastMCP(**ctor_args)
                break
            except TypeError:
                continue

        if host is None:
            print("[fastmcp] WARN: Could not construct FastMCP with known signatures.")
            return

        # Try to set a display name if available
        for attr in ("name", "title"):
            if getattr(host, attr, None) in (None, "", "FastMCP"):
                try:
                    setattr(host, attr, "rhino")
                except Exception:
                    pass

        # ---- Register tools (try several API shapes) ----
        def _register(name, description, params, endpoint):
            def _fn(**kwargs):
                declared = {p["name"] for p in params} if params else set()
                narrowed = {k: v for k, v in kwargs.items()} if not declared else {k: v for k, v in kwargs.items() if k in declared}
                return post_json(endpoint, narrowed)

            schema = {
                "type": "object",
                "properties": {p["name"]: {"type": p.get("type", "string")} for p in (params or [])},
                "required": [p["name"] for p in (params or [])],
            }

            ok = False

            # 1) host.tools.register(...)
            tools_ns = getattr(host, "tools", None)
            if tools_ns and hasattr(tools_ns, "register"):
                try:
                    tools_ns.register(name=name, description=description, parameters=schema, handler=_fn)
                    ok = True
                except Exception:
                    pass

            # 2) host.register_tool(...)
            if not ok and hasattr(host, "register_tool"):
                try:
                    host.register_tool(name=name, description=description, parameters=schema, handler=_fn)
                    ok = True
                except Exception:
                    pass

            # 3) host.add_tool(...)
            if not ok and hasattr(host, "add_tool"):
                try:
                    host.add_tool(name=name, description=description, parameters=schema, handler=_fn)
                    ok = True
                except Exception:
                    pass

            if not ok:
                print(f"[fastmcp] WARN: Could not register tool '{name}' via v2 API; HTTP shim still active.")

        for spec in TOOLS_SPEC:
            _register(spec["name"], spec.get("description", ""), spec.get("parameters", []), spec["endpoint"])

        # ---- Start FastMCP v2 server (try common method names) ----
        for method in ("run_http", "serve_http", "start_http", "run"):
            fn = getattr(host, method, None)
            if callable(fn):
                try:
                    fn(host="127.0.0.1", port=5174)  # separate port from the HTTP shim (5173)
                except TypeError:
                    fn()
                print("[fastmcp] v2 MCP host running (likely on 127.0.0.1:5174)")
                return

        print("[fastmcp] WARN: No known HTTP runner on FastMCP v2 host; MCP-native server not started.")

    except Exception as e:
        print(f"[fastmcp] INFO: Skipping native FastMCP host setup: {e}")

def start_fastmcp_thread():
    t = threading.Thread(target=try_start_fastmcp_native, daemon=True)
    t.start()

# ---------------------- Main ----------------------

if __name__ == "__main__":
    # Start FastMCP v2 host in the background (best-effort)
    start_fastmcp_thread()

    # Start the HTTP shim your CLI already uses
    uvicorn.run(app, host="127.0.0.1", port=5173)
