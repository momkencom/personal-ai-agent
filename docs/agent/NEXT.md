# Next Tasks

Prioritized backlog; update after each verified increment.

1. Verify MCP protocol, process lifecycle and configuration bounds
   - Run `python -m unittest -v` in a real checkout.
   - Verify malformed JSON-RPC responses and invalid schemas fail closed.
   - Verify oversized output, early child exit, timeout, full-queue shutdown and invalid process settings.
   - Check GitHub Actions for exact PR head SHAs; missing runs are not a pass.

2. Review remaining process supervision limits
   - Consider process-tree termination, CPU/memory limits and safe diagnostics without leaking provider secrets.
   - Keep stdio framing, bounded queues, and read-only execution.

3. Design per-user provider authorization
   - Define OAuth account ownership and encrypted token storage before enabling any shared provider credential path.
   - Keep write-capable tools disabled until approval is bound to user, plugin, tool, arguments and an expiring one-time execution record.

4. Marketplace usability
   - Add safe tool discovery display and provider connection status without exposing secrets.
   - Distinguish catalog installation from provider authorization.

5. Production readiness
   - Add CSRF/session hardening, MFA/recovery plan, distributed rate limiting, observability and backup/restore procedures.

## Blockers
- No confirmed per-user OAuth credential flow or encrypted credential store.
- No local repository execution environment was established in this session; test results must come from a real local run or GitHub Actions.
