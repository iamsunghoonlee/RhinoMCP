# RhinoMCP 

connects Rhino to AI agents through the Model Context Protocol (MCP), allowing AI agents to directly interact with Rhino. This integration enables prompt assisted script query. Addition of tools is in WIP.

## Installation Instructions
1. Create Virtual Environment
python -m venv .venv

2. Activate Virtual Environment
.venv\Scripts\activate 

3. Install Dependencies
pip install -r requirements.txt
<br>
<br>
<br>

## Usage Instruction
1. Folder Structure
> RhinoMCP/  
> tools/  
> &nbsp;&nbsp;&nbsp;&nbsp;box_tools.py  
> &nbsp;&nbsp;&nbsp;&nbsp;brep_tools.py  
> &nbsp;&nbsp;&nbsp;&nbsp;loft_tools.py  
> &nbsp;&nbsp;&nbsp;&nbsp;view_tools.py  
> in_rhino/  
> &nbsp;&nbsp;&nbsp;&nbsp;rhino_server_in_rhino.py&nbsp;&nbsp;&nbsp;&nbsp;← NEW threaded server (runs inside Rhino UI)  
> mcp/  
> &nbsp;&nbsp;&nbsp;&nbsp;rhino_mcp_host.py&nbsp;&nbsp;&nbsp;&nbsp;← MCP host (FastMCP v2 + HTTP shim)  
> chat/  
> &nbsp;&nbsp;&nbsp;&nbsp;local_cli_chat.py&nbsp;&nbsp;&nbsp;&nbsp;← optional CLI chat for testing  

2. Usage Steps
    1. Start Rhino-side server  
    Open Rhino normally (so you have your main modeling window).  
    Open Script Editor → New → Python (CPython).  
    Paste in the rhino_server_in_rhino.py script I gave you (the threaded version).  
    Run it.  
    <br>
    2. Start the MCP Host (outside Rhino)  
    > cd\\"downloaded repository"
    > (in the terminal)  
    > .venv\Scripts\Activate.ps1  
    > python mcp\rhino_mcp_host.py  
    <br>
    3. Start the LLM (Ollama) Chat Interface 
    > ollama serve  
    > cd\\"downloaded repository"  
    > python chat\local_cli_chat.py



## Technology Requirements
- Python                      3.10
- fastmcp                     2.12.4
- fastapi                     0.119.0
- uvicorn                     0.35.0
- requests                    2.32.5
- pydantic                    2.11.9
- typing_extensions           4.15.0
- rhinoinside                 0.8.2
- ollama                      0.5.4