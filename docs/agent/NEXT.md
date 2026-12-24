# Next Tasks

Prioritized backlog; update after each verified increment.

1. Verify MCP protocol and process lifecycle changes
   - Run `python -m unittest -v` in a real checkout.
   - Confirm valid initialize/tools/list/tools/call flows still work.
   - Confirm malformed JSON-RPC envelopes, mismatched IDs, malformed errors and invalid tools/list results fail closed.
   - Confirm oversized stdout lines, early child exit, timeout and full-queue shutdown terminate cleanly.
   - Check GitHub Actions for the exact new PR head SHA; do not infer success from missing runs.

2. Review process supervision limits
   - Consider startup timeout, total response budget, process resource limits and stderr observability without leaking provider secrets.
   - Keep the current stdio protocol and dependency-free design.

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
