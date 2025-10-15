# rhino_mcp_server.py
# Minimal MCP server exposing a few Rhino tools.
# Works file-based via rhino3dm; optionally switches to Rhino.Compute if configured.

import os
import io
import base64
import tempfile
from typing import Optional, List, Dict, Any
import argparse

# ---- MCP server (Python) ----
from fastmcp import FastMCP


# ---- Geometry backends ----
import rhino3dm
import compute_rhino3d as compute

USE_COMPUTE = bool(os.getenv("RHINO_COMPUTE_URL"))

if USE_COMPUTE:
    try:
        import compute_rhino3d.Util as rhutil
        # rhutil.authToken = os.getenv("RHINO_COMPUTE_KEY", "")
        rhutil.url = os.environ["RHINO_COMPUTE_URL"]
    except Exception:
        USE_COMPUTE = False

mcp = FastMCP("rhino")

# --------------------------
# Simple in-memory document
# --------------------------
_DOC = rhino3dm.File3dm()
_ACTIVE_LAYERS: Dict[str, int] = {}  # name -> index


def _ensure_layer(name: str) -> int:
    """Create (or return) a layer index by name in the File3dm doc."""
    global _DOC, _ACTIVE_LAYERS
    if name in _ACTIVE_LAYERS:
        return _ACTIVE_LAYERS[name]
    layer = rhino3dm.Layer()
    layer.Name = name
    idx = _DOC.Layers.Add(layer)
    _ACTIVE_LAYERS[name] = idx
    return idx


def _brep_to_b64(brep: rhino3dm.Brep) -> str:
    """Return a base64-encoded .3dm containing just this brep (for tool return)."""
    temp_doc = rhino3dm.File3dm()
    temp_doc.Objects.AddBrep(brep)
    mem = io.BytesIO()
    temp_doc.Write(mem, 8)  # Rhino 8 .3dm
    return base64.b64encode(mem.getvalue()).decode("ascii")


@mcp.tool(description="Reset the in-memory .3dm document.")
def doc_new() -> str:
    """
    Creates a fresh, empty in-memory .3dm document.
    Returns: status message.
    """
    global _DOC, _ACTIVE_LAYERS
    _DOC = rhino3dm.File3dm()
    _ACTIVE_LAYERS = {}
    return "New Rhino3dm document created."


@mcp.tool(description="Create a box by dimensions and optionally assign to a layer.")
def create_box(width: float, depth: float, height: float, layer: str = "Default") -> Dict[str, Any]:
    assert width > 0 and depth > 0 and height > 0, "All dimensions must be positive."

    # Axis-aligned box from (0,0,0) to (w,d,h)
    p0 = rhino3dm.Point3d(0, 0, 0)
    p1 = rhino3dm.Point3d(width, depth, height)
    bbox = rhino3dm.BoundingBox(p0, p1)
    
    # Build Brep (no Box.ToBrep needed)
    # Option A: from BoundingBox
    box = rhino3dm.Box(bbox)
    brep = rhino3dm.Brep.CreateFromBox(box)

    # Option B: from a Box (equivalent)
    # box = rhino3dm.Box(bbox)
    # brep = rhino3dm.Brep.CreateFromBox(box)

    layer_index = _ensure_layer(layer)
    attrs = rhino3dm.ObjectAttributes()
    attrs.LayerIndex = layer_index
    _DOC.Objects.AddBrep(brep, attrs)
    return {"layer": layer, "b64_3dm": _brep_to_b64(brep)}


@mcp.tool(description="Create a sphere by center and radius, optionally assign to a layer.")
def create_sphere(cx: float, cy: float, cz: float, radius: float, layer: str = "Default") -> Dict[str, Any]:
    """
    Creates a sphere. Returns: { 'layer': str, 'b64_3dm': str }
    """
    assert radius > 0, "Radius must be positive."
    sphere = rhino3dm.Sphere(rhino3dm.Point3d(cx, cy, cz), radius)
    brep = sphere.ToBrep()

    layer_index = _ensure_layer(layer)
    _DOC.Objects.AddBrep(brep, rhino3dm.ObjectAttributes(LayerIndex=layer_index))
    return {"layer": layer, "b64_3dm": _brep_to_b64(brep)}


@mcp.tool(description="Add (or ensure) a named layer in the current document.")
def add_layer(name: str) -> Dict[str, Any]:
    """
    Adds a layer if missing. Returns: { 'layer': str, 'index': int }
    """
    idx = _ensure_layer(name)
    return {"layer": name, "index": idx}


@mcp.tool(description="List layers in the current document.")
def list_layers() -> List[str]:
    """
    Returns layer names.
    """
    return [lyr.Name for lyr in _DOC.Layers]


@mcp.tool(description="List number of objects currently in the in-memory document.")
def doc_stats() -> Dict[str, int]:
    """
    Returns: { 'object_count': int, 'layer_count': int }
    """
    return {"object_count": len(_DOC.Objects), "layer_count": len(_DOC.Layers)}


@mcp.tool(description="Save the in-memory .3dm to disk and return the path.")
def save_3dm(path: Optional[str] = None) -> str:
    global _DOC
    if path is None:
        fd, tmp = tempfile.mkstemp(prefix="rhino_mcp_", suffix=".3dm")
        os.close(fd)
        path = tmp
    else:
        # add .3dm if missing
        base, ext = os.path.splitext(path)
        if ext.lower() != ".3dm":
            path = path + ".3dm"
    _DOC.Write(path, 8)
    return path

def _brep_to_b64(brep: rhino3dm.Brep) -> str:
    """Return a base64-encoded .3dm containing just this brep (for tool return)."""
    temp_doc = rhino3dm.File3dm()
    temp_doc.Objects.AddBrep(brep)

    # Write to a temporary .3dm file (rhino3dm requires a path)
    fd, tmp_path = tempfile.mkstemp(prefix="rhino_mcp_", suffix=".3dm")
    os.close(fd)
    ok = temp_doc.Write(tmp_path, 8)  # Rhino 8 .3dm
    try:
        if not ok:
            raise RuntimeError("Failed to write temporary .3dm")
        with open(tmp_path, "rb") as f:
            data = f.read()
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass

    return base64.b64encode(data).decode("ascii")

if __name__ == "__main__":
    print("🚀Starting server... ")
    
    # Debug Mode
    #  uv run mcp dev server.py

    # Production Mode
    # uv run server.py --server_type=sse

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--transport", choices=["http", "sse", "stdio"], default="http")

    args = parser.parse_args()

    # FastMCP supports stdio and SSE modes; SSE is convenient for LlamaIndex HTTP clients.
    print(f"🚀 Starting server on {args.host}:{args.port} ({args.transport})")
    if args.transport == "stdio":
        mcp.run()  # stdio
    else:
        mcp.run(transport=args.transport, host=args.host, port=args.port)  # http/sse
