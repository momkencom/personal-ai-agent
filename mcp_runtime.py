"""Per-request MCP access for installed plugins.

Admin-configured credentials are shared deployment credentials. HTTP access is
therefore disabled unless the operator explicitly opts in.
"""
import os

import mcp_client
import mcp_process
import mcp_registry


class MCPRuntimeError(RuntimeError):
    pass


def _server(plugin_id, environ):
    if environ.get("AGENT_MCP_ALLOW_SHARED_CREDENTIALS") != "1":
        raise MCPRuntimeError("shared MCP credentials are disabled")
    registry = environ.get("AGENT_MCP_SERVERS", "{}")
    try:
        spec = mcp_registry.load_server_spec(registry, plugin_id, environ)
        return mcp_process.MCPProcess(spec)
    except (mcp_registry.RegistryError, ValueError) as error:
        raise MCPRuntimeError(str(error)) from None


def discover_tools(plugin_id, environ=None):
    """Discover tools from one trusted server and always close its process."""
    server = _server(plugin_id, os.environ if environ is None else environ)
    try:
        return server.start()
    except mcp_client.MCPError as error:
        raise MCPRuntimeError(str(error)) from None
    finally:
        server.close()


def call_read_only(plugin_id, name, arguments, environ=None):
    """Call a single explicitly annotated read-only tool and close the server."""
    server = _server(plugin_id, os.environ if environ is None else environ)
    try:
        tools = server.start()
        matches = [tool for tool in tools if isinstance(tool, dict) and tool.get("name") == name]
        if len(matches) != 1:
            raise mcp_client.MCPError("MCP tool is missing or ambiguous")
        mcp_client.validate_tool_arguments(matches[0].get("inputSchema", {}), arguments)
        return server.call_read_only(name, arguments)
    except (mcp_client.MCPError, ValueError) as error:
        raise MCPRuntimeError(str(error)) from None
    finally:
        server.close()
