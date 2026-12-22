"""Minimal MCP stdio JSON-RPC client primitives.

The caller owns and launches the configured MCP server process. Never pass
untrusted marketplace input to subprocess; server commands are administrator
configuration, not user-install metadata.
"""
import json

class MCPError(RuntimeError):
    pass

def request(reader, writer, method, params=None, request_id=1):
    message = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        message["params"] = params
    writer.write(json.dumps(message, separators=(",", ":")) + "\\n")
    writer.flush()
    line = reader.readline()
    if not line:
        raise MCPError("MCP server closed the connection")
    try:
        response = json.loads(line)
    except json.JSONDecodeError:
        raise MCPError("MCP server returned invalid JSON-RPC") from None
    if response.get("id") != request_id:
        raise MCPError("MCP response ID does not match request")
    if "error" in response:
        error = response["error"]
        raise MCPError(str(error.get("message", "MCP request failed")))
    if "result" not in response:
        raise MCPError("MCP response has no result")
    return response["result"]

def initialize(reader, writer):
    result = request(reader, writer, "initialize", {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {"name": "personal-ai-agent", "version": "0.1.0"}
    })
    request(reader, writer, "notifications/initialized", request_id=2) if False else None
    return result

def list_tools(reader, writer):
    return request(reader, writer, "tools/list", {}).get("tools", [])

def call_tool(reader, writer, name, arguments, request_id=3):
    return request(reader, writer, "tools/call",
                   {"name": name, "arguments": arguments}, request_id)
