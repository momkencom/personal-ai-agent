"""Trusted, administrator-supplied MCP server configuration."""
import json
import re

PLUGIN_IDS = {"gmail", "github", "google-calendar", "slack"}
_ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]*$")

class RegistryError(ValueError):
    pass

def load_server_spec(registry_json, plugin_id, environ):
    """Resolve one configured server without accepting commands from requests.

    Registry values contain argv arrays and child-env-to-parent-env-name maps;
    secret values are read from the process environment and never persisted.
    """
    if plugin_id not in PLUGIN_IDS:
        raise RegistryError("plugin is not supported")
    try:
        registry = json.loads(registry_json)
    except (TypeError, json.JSONDecodeError):
        raise RegistryError("AGENT_MCP_SERVERS must be valid JSON") from None
    if not isinstance(registry, dict) or set(registry) - PLUGIN_IDS:
        raise RegistryError("registry must be an object with supported plugin IDs")
    config = registry.get(plugin_id)
    if config is None:
        raise RegistryError("MCP server is not configured for this plugin")
    if not isinstance(config, dict) or set(config) - {"command", "env"}:
        raise RegistryError("server config may contain only command and env")
    command = config.get("command")
    if (not isinstance(command, list) or not 1 <= len(command) <= 32 or
            any(not isinstance(part, str) or not part or "\\0" in part for part in command)):
        raise RegistryError("command must be a non-empty argv array of at most 32 strings")
    mapping = config.get("env", {})
    if not isinstance(mapping, dict):
        raise RegistryError("env must map child variable names to parent variable names")
    child_env = {}
    for child_name, parent_name in mapping.items():
        if (not isinstance(child_name, str) or not _ENV_NAME.fullmatch(child_name) or
                not isinstance(parent_name, str) or not _ENV_NAME.fullmatch(parent_name)):
            raise RegistryError("environment variable names must use uppercase letters, digits and underscores")
        value = environ.get(parent_name)
        if not isinstance(value, str) or not value:
            raise RegistryError("required server environment variable is not configured: " + parent_name)
        child_env[child_name] = value
    return {"command": tuple(command), "env": child_env}
