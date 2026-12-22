"""Small MCP stdio JSON-RPC client primitives.

Process creation and configuration belong to trusted deployment code.
Never derive executable commands or environment variables from marketplace
metadata or install requests.
"""
import json

PROTOCOL_VERSION = "2025-03-26"

class MCPError(RuntimeError):
    pass

def _write(writer, message):
    writer.write(json.dumps(message, separators=(",", ":")) + "\n")
    writer.flush()

def notify(writer, method, params=None):
    message = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        message["params"] = params
    _write(writer, message)

def request(reader, writer, method, params=None, request_id=1):
    message = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        message["params"] = params
    _write(writer, message)
    while True:
        line = reader.readline()
        if not line:
            raise MCPError("MCP server closed the connection")
        try:
            response = json.loads(line)
        except json.JSONDecodeError:
            raise MCPError("MCP server returned invalid JSON-RPC") from None
        # Servers may send notifications while a request is in flight.
        if "id" not in response:
            continue
        if response.get("id") != request_id:
            raise MCPError("MCP response ID does not match request")
        if "error" in response:
            error = response["error"]
            raise MCPError(str(error.get("message", "MCP request failed")))
        if "result" not in response:
            raise MCPError("MCP response has no result")
        return response["result"]

def initialize(reader, writer, request_id=1):
    result = request(reader, writer, "initialize", {
        "protocolVersion": PROTOCOL_VERSION,
        "capabilities": {},
        "clientInfo": {"name": "personal-ai-agent", "version": "0.1.0"}
    }, request_id=request_id)
    notify(writer, "notifications/initialized")
    return result

def list_tools(reader, writer, request_id=2):
    result = request(reader, writer, "tools/list", {}, request_id=request_id)
    return result.get("tools", [])

def call_tool(reader, writer, name, arguments, request_id=3):
    if not isinstance(name, str) or not name:
        raise ValueError("tool name must be a non-empty string")
    if not isinstance(arguments, dict):
        raise ValueError("tool arguments must be an object")
    return request(reader, writer, "tools/call",
                   {"name": name, "arguments": arguments}, request_id)


def call_read_only_tool(reader, writer, tools, name, arguments, request_id=4):
    """Call only a tool the server explicitly marks as read-only.

    MCP annotations are server-provided hints, not a substitute for
    deployment-level trust. Missing or false hints fail closed.
    """
    if not isinstance(tools, list):
        raise ValueError("tools must be a list returned by tools/list")
    matches = [tool for tool in tools if isinstance(tool, dict) and tool.get("name") == name]
    if len(matches) != 1:
        raise MCPError("MCP tool is missing or ambiguous")
    annotations = matches[0].get("annotations")
    if not isinstance(annotations, dict) or annotations.get("readOnlyHint") is not True:
        raise MCPError("MCP tool is not explicitly marked read-only")
    return call_tool(reader, writer, name, arguments, request_id)
