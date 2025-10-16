# rhino_server_in_rhino.py  — run this INSIDE Rhino (Script Editor, CPython)
# Non-blocking FastAPI server using the active UI document.

import threading
import importlib
import traceback
import Rhino
import scriptcontext as sc

from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn
from uvicorn import Config, Server

# Attach to the visible UI document
sc.doc = Rhino.RhinoDoc.ActiveDoc

app = FastAPI(title="Rhino MCP (In-UI, threaded)")
_server = None  # keep a global reference so it doesn't get GC'd
_running = False

def ok(data=None, **kw):
    out = {"ok": True}
    if data is not None:
        out["data"] = data
    out.update(kw)
    return JSONResponse(out)

def err(msg, **kw):
    return JSONResponse({"ok": False, "error": str(msg), **kw}, status_code=500)

def load_tools():
    for m in ["tools.box_tools", "tools.brep_tools", "tools.loft_tools", "tools.view_tools"]:
        try:
            mod = importlib.import_module(m)
            func = getattr(mod, "register_tools", None)
            if func:
                # support both signatures
                try:
                    if func.__code__.co_argcount <= 1:
                        func(app)
                    else:
                        func(app, ok, err)
                except Exception:
                    traceback.print_exc()
        except Exception:
            traceback.print_exc()

@app.get("/health")
def health():
    return ok({"inRhino": True, "units": sc.doc.ModelUnitSystem.ToString()})

@app.post("/admin/shutdown")
def shutdown():
    global _server, _running
    if _server:
        _server.should_exit = True
        _running = False
        return ok({"message": "Server shutting down"})
    return err("Server not running")

def _serve(host="127.0.0.1", port=8002):
    global _server, _running
    config = Config(app=app, host=host, port=port, log_level="info", loop="asyncio", reload=False)
    _server = Server(config)
    _running = True
    _server.run()
    _running = False

def start_server(host="127.0.0.1", port=8002):
    """Start uvicorn in a background thread so Rhino UI stays responsive."""
    global _running
    if _running:
        print(f"[RhinoMCP] Server already running on http://{host}:{port}")
        return
    load_tools()
    th = threading.Thread(target=_serve, args=(host, port), daemon=True)
    th.start()
    print(f"[RhinoMCP] Server starting on http://{host}:{port} (threaded). Rhino UI remains responsive.")

# Entry point when running inside Rhino Script Editor:
start_server(host="127.0.0.1", port=8002)
