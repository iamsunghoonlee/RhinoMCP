# chat/local_cli_chat.py
# Minimal chat loop using Ollama's OpenAI-compatible endpoint + basic tool routing to the MCP host.
# NOTE: This is intentionally small & pragmatic — enough to prove the outside-Rhino chat loop.

import requests
import json
import sys

OLLAMA_BASE = "http://127.0.0.1:11434/v1"
MODEL = "llama3.1"  # ensure you've pulled it: `ollama pull llama3.1`
MCP_BASE = "http://127.0.0.1:5173"

def list_mcp_tools():
    r = requests.get(f"{MCP_BASE}/tools")
    r.raise_for_status()
    return r.json()

def call_mcp_tool(tool_name, args):
    # FastMCP HTTP mode uses POST /call/<tool>
    r = requests.post(f"{MCP_BASE}/call/{tool_name}", json=args or {})
    r.raise_for_status()
    return r.json()

def main():
    tools = list_mcp_tools()
    # Convert MCP tools to OpenAI function schema for the model
    functions = []
    for t in tools:
        # t example: {"name": "...", "description": "...", "parameters": [{"name": "...", "type":"number", ...}]}
        props = {}
        required = []
        for p in t.get("parameters", []):
            ptype = p.get("type", "string")
            props[p["name"]] = {"type": ptype}
            required.append(p["name"])
        fn = {
            "name": t["name"],
            "description": t.get("description", ""),
            "parameters": {
                "type": "object",
                "properties": props,
                "required": required if required else [],
            },
        }
        functions.append(fn)

    system = (
        "You are an assistant that can call tools to operate Rhino via MCP. "
        "Only call a tool when explicitly needed to fulfill the user's request. "
        "Otherwise, answer normally."
    )

    messages = [{"role": "system", "content": system}]
    print("Connected. Type messages; Ctrl+C to quit.\n")

    while True:
        try:
            user = input("You: ")
        except KeyboardInterrupt:
            print("\nBye.")
            break
        messages.append({"role": "user", "content": user})

        # Send to Ollama (OpenAI-compatible Chat Completions)
        payload = {
            "model": MODEL,
            "messages": messages,
            "tools": [
                {
                    "type": "function",
                    "function": fn
                } for fn in functions
            ],
            "tool_choice": "auto",
            "stream": False
        }
        r = requests.post(f"{OLLAMA_BASE}/chat/completions", json=payload)
        r.raise_for_status()
        data = r.json()

        choice = data["choices"][0]
        msg = choice["message"]

        if "tool_calls" in msg and msg["tool_calls"]:
            # Execute each tool call via MCP, append result, and ask model to continue
            for tc in msg["tool_calls"]:
                fn_name = tc["function"]["name"]
                args = tc["function"].get("arguments", {})
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except:
                        args = {}
                print(f"[tool] {fn_name}({args})")
                tool_result = call_mcp_tool(fn_name, args)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.get("id", fn_name),
                    "name": fn_name,
                    "content": json.dumps(tool_result)
                })

            # Ask model to continue with the results
            payload2 = {
                "model": MODEL,
                "messages": messages,
                "stream": False
            }
            r2 = requests.post(f"{OLLAMA_BASE}/chat/completions", json=payload2)
            r2.raise_for_status()
            data2 = r2.json()
            final = data2["choices"][0]["message"]["content"]
            print(f"LLM: {final}\n")
            messages.append({"role": "assistant", "content": final})

        else:
            # No tool call — just print assistant text
            content = msg.get("content", "")
            print(f"LLM: {content}\n")
            messages.append({"role": "assistant", "content": content})

if __name__ == "__main__":
    try:
        main()
    except requests.ConnectionError as e:
        print(f"Connection error: {e}", file=sys.stderr)
        sys.exit(1)
