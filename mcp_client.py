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
    if not isinstance(method, str) or not method:
        raise ValueError("MCP method must be a non-empty string")
    if isinstance(request_id, bool) or not isinstance(request_id, (str, int)):
        raise ValueError("MCP request ID must be a string or integer")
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
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise MCPError("MCP server returned invalid JSON-RPC") from None
        if not isinstance(response, dict) or response.get("jsonrpc") != "2.0":
            raise MCPError("MCP server returned an invalid JSON-RPC envelope")
        # Ignore valid server notifications while a request is in flight.
        if "id" not in response:
            if not isinstance(response.get("method"), str) or not response["method"]:
                raise MCPError("MCP server returned an invalid notification")
            continue
        response_id = response["id"]
        if isinstance(response_id, bool) or not isinstance(response_id, (str, int)) or response_id != request_id or type(response_id) is not type(request_id):
            raise MCPError("MCP response ID does not match request")
        has_error = "error" in response
        has_result = "result" in response
        if has_error == has_result:
            raise MCPError("MCP response must contain exactly one of result or error")
        if has_error:
            error = response["error"]
            if (not isinstance(error, dict) or isinstance(error.get("code"), bool)
                    or not isinstance(error.get("code"), int)
                    or not isinstance(error.get("message"), str)):
                raise MCPError("MCP server returned a malformed error object")
            raise MCPError(error["message"] or "MCP request failed")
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
    if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
        raise MCPError("MCP tools/list returned an invalid result")
    return result["tools"]

def call_tool(reader, writer, name, arguments, request_id=3):
    if not isinstance(name, str) or not name:
        raise ValueError("tool name must be a non-empty string")
    if not isinstance(arguments, dict):
        raise ValueError("tool arguments must be an object")
    return request(reader, writer, "tools/call",
                   {"name": name, "arguments": arguments}, request_id)



def validate_tool_arguments(schema, arguments):
    """Validate MCP tool arguments against a supported JSON Schema subset."""
    def invalid(path, reason):
        raise MCPError("invalid tool arguments at " + path + ": " + reason)

    def validate_schema(rule, path, depth):
        if depth > 32 or not isinstance(rule, dict):
            invalid(path, "invalid or excessively nested schema")
        supported = {"object", "array", "string", "boolean", "null", "integer", "number"}
        kind = rule.get("type")
        if kind is not None and (not isinstance(kind, str) or kind not in supported):
            invalid(path, "unsupported schema type")
        for low, high in (("minLength", "maxLength"), ("minItems", "maxItems")):
            for key in (low, high):
                if key in rule and (isinstance(rule[key], bool) or not isinstance(rule[key], int) or rule[key] < 0):
                    invalid(path, "malformed " + key + " constraint")
            if low in rule and high in rule and rule[low] > rule[high]:
                invalid(path, low + " exceeds " + high)
        for key in ("minimum", "maximum"):
            if key in rule and (isinstance(rule[key], bool) or not isinstance(rule[key], (int, float)) or not __import__("math").isfinite(rule[key])):
                invalid(path, "malformed " + key + " constraint")
        if "minimum" in rule and "maximum" in rule and rule["minimum"] > rule["maximum"]:
            invalid(path, "minimum exceeds maximum")
        if "enum" in rule and (not isinstance(rule["enum"], list) or not rule["enum"]):
            invalid(path, "malformed enum constraint")
        if "properties" in rule:
            if not isinstance(rule["properties"], dict) or any(not isinstance(k, str) for k in rule["properties"]):
                invalid(path, "malformed properties constraint")
            for key, child in rule["properties"].items():
                validate_schema(child, path + "." + key, depth + 1)
        if "required" in rule:
            required = rule["required"]
            if not isinstance(required, list) or any(not isinstance(k, str) for k in required) or len(set(required)) != len(required):
                invalid(path, "malformed required constraint")
        if "additionalProperties" in rule:
            extra = rule["additionalProperties"]
            if not isinstance(extra, (bool, dict)):
                invalid(path, "malformed additionalProperties constraint")
            if isinstance(extra, dict):
                validate_schema(extra, path + ".*", depth + 1)
        if "items" in rule:
            validate_schema(rule["items"], path + "[]", depth + 1)

    def check(rule, value, path, depth):
        if depth > 32 or not isinstance(rule, dict):
            invalid(path, "invalid or excessively nested schema")
        for key in ("minLength", "maxLength", "minItems", "maxItems"):
            if key in rule and (isinstance(rule[key], bool) or not isinstance(rule[key], int) or rule[key] < 0):
                invalid(path, "malformed " + key + " constraint")
        for key in ("minimum", "maximum"):
            if key in rule and (isinstance(rule[key], bool) or not isinstance(rule[key], (int, float))):
                invalid(path, "malformed " + key + " constraint")
        if "enum" in rule and not isinstance(rule["enum"], list):
            invalid(path, "malformed enum constraint")
        if "properties" in rule and not isinstance(rule["properties"], dict):
            invalid(path, "malformed properties constraint")
        if "required" in rule and (not isinstance(rule["required"], list) or any(not isinstance(x, str) for x in rule["required"])):
            invalid(path, "malformed required constraint")
        if "additionalProperties" in rule and not isinstance(rule["additionalProperties"], (bool, dict)):
            invalid(path, "malformed additionalProperties constraint")
        kind = rule.get("type")
        types = {"object": dict, "array": list, "string": str,
                 "boolean": bool, "null": type(None)}
        if kind == "integer":
            if isinstance(value, bool) or not isinstance(value, int):
                invalid(path, "expected integer")
        elif kind == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                invalid(path, "expected number")
        elif kind in types:
            if not isinstance(value, types[kind]):
                invalid(path, "expected " + kind)
        elif kind is not None:
            invalid(path, "unsupported schema type")
        if "enum" in rule:
            choices = rule["enum"]
            if not isinstance(choices, list) or value not in choices:
                invalid(path, "value is not an allowed enum member")
        if "const" in rule and value != rule["const"]:
            invalid(path, "value does not match const")
        if isinstance(value, str):
            if len(value) < rule.get("minLength", 0):
                invalid(path, "string is too short")
            if "maxLength" in rule and len(value) > rule["maxLength"]:
                invalid(path, "string is too long")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "minimum" in rule and value < rule["minimum"]:
                invalid(path, "number is below minimum")
            if "maximum" in rule and value > rule["maximum"]:
                invalid(path, "number is above maximum")
        if isinstance(value, dict):
            properties = rule.get("properties", {})
            required = rule.get("required", [])
            if not isinstance(properties, dict) or not isinstance(required, list) or any(not isinstance(x, str) for x in required):
                invalid(path, "malformed object schema")
            missing = [key for key in required if key not in value]
            if missing:
                invalid(path, "missing required property " + missing[0])
            additional = rule.get("additionalProperties", True)
            for key, item in value.items():
                child_path = path + "." + key
                if key in properties:
                    check(properties[key], item, child_path, depth + 1)
                elif additional is False:
                    invalid(child_path, "additional property is not allowed")
                elif isinstance(additional, dict):
                    check(additional, item, child_path, depth + 1)
        if isinstance(value, list):
            if len(value) < rule.get("minItems", 0):
                invalid(path, "array has too few items")
            if "maxItems" in rule and len(value) > rule["maxItems"]:
                invalid(path, "array has too many items")
            items = rule.get("items")
            if items is not None:
                if not isinstance(items, dict):
                    invalid(path, "malformed array item schema")
                for index, item in enumerate(value):
                    check(items, item, path + "[" + str(index) + "]", depth + 1)

    if not isinstance(arguments, dict):
        raise MCPError("tool arguments must be an object")
    validate_schema(schema, "$", 0)
    check(schema, arguments, "$", 0)
    return arguments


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
