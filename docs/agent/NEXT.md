# Next Tasks

Prioritized backlog; update after each verified increment.

1. Verify MCP JSON-RPC hardening
   - Run `python -m unittest -v`.
   - Confirm valid initialize/tools/list/tools/call flows still work.
   - Confirm malformed envelopes, mismatched IDs, malformed errors and invalid tools/list results fail closed.
   - Check GitHub Actions for the PR head SHA; do not infer success from missing runs.

2. Review MCP process lifecycle and resource bounds
   - Inspect stdout/stderr handling, child termination, response-size limits, timeout behavior and cleanup.
   - Add regression tests for malformed/oversized output and process exit races.

3. Design per-user provider authorization
   - Define OAuth account ownership and encrypted token storage before enabling any shared provider credential path.
   - Keep write-capable tools disabled until approval is bound to user, plugin, tool, arguments and an expiring one-time execution record.

4. Marketplace usability
   - Add safe tool discovery display and provider connection status without exposing secrets.
   - Distinguish catalog installation from provider authorization.

5. Production readiness
   - Add deployment controls, CSRF/session hardening, MFA/recovery plan, distributed rate limiting, observability and backup/restore procedures.
   - Keep localhost-only deployment guidance until security review is complete.

## Blockers
- No confirmed per-user OAuth credential flow or encrypted credential store.
- No local repository execution environment was established in this session; test results must come from an actual local run or GitHub Actions.
