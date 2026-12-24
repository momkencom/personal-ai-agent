# Handoff

## Resume here
1. Open repository momkencom/personal-ai-agent.
2. Inspect branch fix/mcp-process-config-bounds and its latest commit.
3. Review mcp_process.py constructor validation, test_agent.py regression coverage, and README resource-limit documentation.
4. Run `python -m unittest -v` in a real checkout. Tests were not run in this session.
5. Open/check the draft PR and inspect CI for the exact head SHA.
6. Fix failures before starting provider authorization work.

## Current implementation scope
- JSON-RPC response envelope validation and type-sensitive request ID correlation in the preceding PR chain.
- Stop-aware bounded stdout reader and shutdown cleanup.
- 1 MiB maximum response line and eight-message reader queue.
- Finite positive response timeout capped at 300 seconds.
- Child environment entry validation; PATH cannot be overridden by child configuration.
- Read-only MCP tool invocation remains the only enabled execution policy.

## Do not
- Merge any PR without explicit user approval.
- Enable shared credentials for multi-tenant deployments.
- Enable write tools before per-user OAuth and argument-bound approval exist.
- Claim CI or local tests passed without actual evidence.
