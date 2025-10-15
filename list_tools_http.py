import sys, asyncio
if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from llama_index.tools.mcp import BasicMCPClient

MCP_URL = "http://127.0.0.1:8000/sse"  # SSE transport

async def main():
    client = BasicMCPClient(MCP_URL)
    tools = await client.list_tools()
    print([t.name for t in tools.tools])

asyncio.run(main())