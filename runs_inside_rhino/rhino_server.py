"""
NOTE:

- Reference to RhinoCommmon.dll is added by default

- You can specify your script requirements like:

    # r: <package-specifier> [, <package-specifier>]
    # requirements: <package-specifier> [, <package-specifier>]

    For example this line will ask the runtime to install
    the listed packages before running the script:

    # requirements: pytoml, keras

    You can install specific versions of a package
    using pip-like package specifiers:

    # r: pytoml==0.10.2, keras>=2.6.0

- Use env directive to add an environment path to sys.path automatically
    # env: /path/to/your/site-packages/
"""
#! python3
# requirements: fastapi, uvicorn, pydantic

import rhinoscriptsyntax as rs
import scriptcontext as sc
import math

import System
import System.Collections.Generic
import Rhino

# rhino_inproc_server.py  — Rhino 8 CPython
# Starts a FastAPI server inside Rhino and exposes simple RhinoCommon tools.
# Run via: EditPythonScript → Run, or Rhino command: RunPythonScript

import threading, importlib
from fastapi import FastAPI
import uvicorn

# Core Rhino references
import Rhino, scriptcontext as sc
import os, sys, importlib

# --- Make sure the parent of "tools" is importable ---
# This assumes rhino_server.py sits in the same folder as the "tools" directory.
HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = HERE  # parent that contains "tools"
TOOLS_DIR = os.path.join(PARENT, "tools")

# Add both the parent and the tools folder to sys.path (robust against Rhino staging/temp paths)
for p in (PARENT, TOOLS_DIR):
    if p and os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)


# ---------- FastAPI setup ----------
app = FastAPI(title="Rhino In-Process API")

@app.get("/health")
def health():
    doc = sc.doc
    return {"ok": True, "inRhino": True, "units": str(doc.ModelUnitSystem)}

# ---------- Load tools dynamically ----------
def load_tools():
    """Import each module in /tools and let it attach routes to app."""
    for mod_name in ["tools.brep_tools", "tools.loft_tools"]:  # only what exists
        mod = importlib.import_module(mod_name)
        if hasattr(mod, "register_tools"):
            mod.register_tools(app)

load_tools()

# ---------- Run server ----------
def _serve():
    uvicorn.run(app, host="127.0.0.1", port=5151, log_level="info")

if __name__ == "__main__":
    t = threading.Thread(target=_serve, daemon=True)
    t.start()
    print("✅ Rhino in-process API running at http://127.0.0.1:5151")