# Architecture Decisions

## 2026-12-24 — MCP response validation fails closed
- Require JSON-RPC 2.0 response objects.
- Ignore only well-formed server notifications while awaiting a response.
- Match response IDs with both value and type; booleans must not alias integer IDs.
- Require exactly one of result or error.
- Require JSON-RPC error objects to include an integer code and string message.
- Validate tools/list result structure before returning discovered tools.
- Keep implementation dependency-free and bounded to the existing stdio client.

## Existing security decisions
- Marketplace installation records user intent only; it is not provider authorization.
- MCP server commands and child environment mappings come only from trusted administrator configuration.
- Launch MCP processes with shell execution disabled.
- Only tools explicitly annotated read-only may be called.
- Shared deployment credentials are disabled by default; never treat them as tenant-isolated credentials.
- No write-capable MCP invocation until a durable per-user approval and authorization design is implemented.
