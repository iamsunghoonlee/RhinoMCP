# mcp_proxy_server.py
# pip install fastmcp httpx pydantic
import asyncio, httpx
from fastmcp import FastMCP
from pydantic import BaseModel, Field
import argparse

RHINO_API = "http://127.0.0.1:5151"

mcp = FastMCP("RhinoProxyMCP")

class LoftArgs(BaseModel):
    width: float = Field(..., gt=0)
    depth: float = Field(..., gt=0)
    z0: float
    z1: float

@mcp.tool()
async def health() -> str:
    """Check in-Rhino server health and units."""
    async with httpx.AsyncClient() as c:
        r = await c.get(f"{RHINO_API}/health", timeout=10)
    return r.text

@mcp.tool()
async def loft_demo(args: LoftArgs) -> str:
    """Creates a loft between two rectangles at z0 and z1 (in-Rhino)."""
    async with httpx.AsyncClient() as c:
        r = await c.post(f"{RHINO_API}/tools/loft_demo", json=args.model_dump(), timeout=30)
    return r.text

@mcp.tool()
async def boolean_union_selected() -> str:
    """Boolean-union all currently selected Breps (in-Rhino)."""
    async with httpx.AsyncClient() as c:
        r = await c.post(f"{RHINO_API}/tools/boolean_union_selected", json={}, timeout=30)
    return r.text

# if __name__ == "__main__":
#     # Exposes SSE at http://127.0.0.1:8000/sse by default
#     mcp.run(host="127.0.0.1", port=8000)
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
