# Handoff

## Resume here
1. Open repository momkencom/personal-ai-agent.
2. Inspect branch fix/mcp-process-shutdown and its latest commit.
3. Review mcp_process.py and the new MCPProcessTests in test_agent.py.
4. Run `python -m unittest -v` in a real checkout. This session did not run local tests.
5. Check GitHub Actions for the exact PR head SHA after opening the draft PR.
6. Fix any failures before starting provider authorization work.

## Current implementation scope
- JSON-RPC response envelope validation and type-sensitive request ID correlation (in the preceding PR branch).
- Stop-aware bounded stdout queue writes and reader-thread shutdown.
- Regression coverage for oversized output, early process exit and full-queue shutdown.
- Read-only MCP tool invocation remains the only enabled execution policy.

## Do not
- Merge any PR without explicit user approval.
- Enable shared credentials for multi-tenant deployments.
- Enable write tools before per-user OAuth and argument-bound approval exist.
- Claim CI or local tests passed without actual evidence.
