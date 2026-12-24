# Handoff

## Resume here
1. Open repository momkencom/personal-ai-agent.
2. Verify PR #16 head and inspect its CI status.
3. Review branch docs/per-user-oauth-architecture and `docs/agent/OAUTH_ARCHITECTURE.md`.
4. Run `python -m unittest -v` in a real checkout. Tests were not run in the previous session.
5. Before implementing OAuth, select the first provider, minimum read-only scopes, and deployment KMS/secret-manager integration.
6. Implement owner-scoped connection records and encrypted credentials only with a maintained AEAD library and tests for cross-user isolation and key rotation.

## Current security boundaries
- MCP calls remain read-only.
- Marketplace install does not grant provider authorization.
- Shared process-global provider credentials are not acceptable for multi-tenant deployments.
- No OAuth credentials are currently stored by this design document.
- Do not enable write tools before per-user authorization and argument-bound one-time approvals exist.

## Do not
- Merge any PR without explicit user approval.
- Claim CI or local tests passed without actual evidence.
- Implement custom cryptography or plaintext token fallback.
