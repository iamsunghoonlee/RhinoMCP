# mcp_shell.py — call Rhino MCP tools directly over SSE (no agents, Windows-safe)
import sys, asyncio, json, shlex
if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from llama_index.tools.mcp import BasicMCPClient

MCP_URL = "http://127.0.0.1:8000/sse"  # must match your server banner

def parse_kv(parts):
    """Parse key=value pairs to a dict. Values become int/float when possible."""
    out = {}
    for p in parts:
        if "=" not in p:
            continue
        k, v = p.split("=", 1)
        v = v.strip()
        # try to coerce to number
        try:
            if "." in v:
                v = float(v)
            else:
                v = int(v)
        except Exception:
            pass
        out[k.strip()] = v
    return out

async def call_tool(client: BasicMCPClient, name: str, **kwargs):
    result = await client.call_tool(name, kwargs)
    # result.tools is not returned here; BasicMCPClient.call_tool returns MCP ToolResult-like object
    # Normalize common content to text
    text_parts = []
    for c in getattr(result, "content", []) or []:
        # c may have .text (TextContent), or .type/ .data for blobs
        txt = getattr(c, "text", None)
        if txt is None:
            txt = str(c)
        text_parts.append(txt)
    return "\n".join(text_parts) if text_parts else str(result)

async def main():
    client = BasicMCPClient(MCP_URL)

    # quick modes:
    if len(sys.argv) > 1 and sys.argv[1] == "--demo":
        print("Running: doc_new → create_box → save_3dm ...")
        await client.list_tools()  # also initializes the session
        print(await call_tool(client, "doc_new"))
        print(await call_tool(client, "create_box", width=10, depth=20, height=30, layer="Massing"))
        out = await call_tool(client, "save_3dm")
        print("Saved:", out)
        return

    if len(sys.argv) > 1:
        # one-shot CLI: python mcp_shell.py create_box width=10 depth=20 height=30 layer=Massing
        cmd = sys.argv[1]
        args = parse_kv(sys.argv[2:])
        await client.list_tools()  # initialize
        print(await call_tool(client, cmd, **args))
        return

    # interactive REPL
    print("MCP shell ready. Examples:")
    print("  doc_new")
    print("  create_box width=10 depth=20 height=30 layer=Massing")
    print("  save_3dm")
    print("Type 'exit' to quit.\n")

    await client.list_tools()  # initialize
    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line.lower() in {"exit", "quit", "/exit"}:
            break
        parts = shlex.split(line)
        cmd, rest = parts[0], parts[1:]
        args = parse_kv(rest)
        try:
            out = await call_tool(client, cmd, **args)
            print(out)
        except Exception as e:
            print("Error:", e)

if __name__ == "__main__":
    asyncio.run(main())
