# Next Tasks

Prioritized backlog; update after each verified increment.

1. Verify MCP protocol, process lifecycle and configuration bounds
   - Run `python -m unittest -v` in a real checkout.
   - Verify malformed JSON-RPC responses and invalid schemas fail closed.
   - Verify oversized output, early child exit, timeout, full-queue shutdown and invalid process settings.
   - Check GitHub Actions for exact PR head SHAs; missing runs are not a pass.

2. Complete per-user provider authorization implementation
   - Review `docs/agent/OAUTH_ARCHITECTURE.md`.
   - Select the first provider and minimum read-only scopes.
   - Select deployment KMS/secret-manager integration and maintained AEAD library.
   - Implement state + PKCE + owner-scoped connections + encrypted credentials only after those deployment choices are confirmed.
   - Add cross-user isolation, key rotation, token refresh and revocation tests.
   - Keep write-capable tools disabled until one-time argument-bound approvals are implemented.

3. Marketplace usability
   - Add safe tool discovery display and provider connection status without exposing secrets.
   - Distinguish catalog installation from provider authorization.

4. Production readiness
   - Add CSRF/session hardening, MFA/recovery plan, distributed rate limiting, observability and backup/restore procedures.

## Blockers
- First OAuth provider and exact minimum scopes have not been selected.
- Deployment KMS/secret-manager integration and key-rotation ownership have not been selected.
- No local repository execution environment was established in this session; test results must come from a real local run or GitHub Actions.
