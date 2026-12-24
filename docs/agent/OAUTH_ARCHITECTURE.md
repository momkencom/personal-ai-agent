# Per-user Provider Authorization Architecture

Status: design proposal only; no OAuth provider is connected and no credentials are stored by this document.

## Goals

- A marketplace installation is only a local user preference; it never grants access to a provider account.
- Every provider authorization belongs to exactly one application user and one provider account.
- MCP servers receive only credentials authorized for the requesting user and selected account.
- Tokens are never returned to the dashboard, exposed in tool results, or written to logs.
- Disconnecting an account prevents future tool calls and removes or revokes stored credentials.

## Identity and data model

Use separate records for plugin installation, provider account connection, and encrypted credentials:

- `plugin_installs`: existing per-user marketplace installation state.
- `provider_connections`: opaque connection ID, owner user ID, plugin/provider ID, provider subject/account identifier, granted scopes, status, created/updated timestamps, token expiry, and credential key version. Enforce ownership and uniqueness constraints appropriate to provider account linking.
- `provider_credentials`: connection ID plus encrypted access token and optional refresh token. Never store plaintext token material or include ciphertext in normal API responses.

All reads and writes must be scoped by both connection ID and authenticated owner user ID. A plugin install alone is not proof of a connected account. Avoid storing provider profile fields beyond the minimum needed to display the account.

## OAuth authorization flow

1. Authenticated user starts a connection for an installed plugin.
2. Server creates a cryptographically random, single-use state value bound to the user, plugin, redirect URI, and short expiry. Store only a hash of the state where practical.
3. Use Authorization Code flow with PKCE (S256). Use exact pre-registered redirect URIs; do not accept arbitrary callback URLs from requests.
4. Request the minimum provider scopes required for the selected read-only tools. Explain scopes to the user before redirecting.
5. Callback validates state, expiry, one-time use, user session, provider identity, and PKCE verifier before exchanging the code server-side.
6. Validate token response shape, granted scopes, token type, expiry and provider account identity. Reject unexpected or excessive scopes.
7. Encrypt tokens before persistence, then mark the connection active. Return only non-secret connection metadata.
8. On disconnect, mark the connection revoked first, prevent further tool calls immediately, attempt provider revocation where supported, and delete encrypted token material according to the retention policy.

## Credential encryption and key management

- Use a maintained cryptographic library and an authenticated-encryption construction (for example AES-256-GCM or ChaCha20-Poly1305); never implement cryptography manually.
- Use a deployment-managed key-encryption key from a KMS or secret manager. Do not store the master key in SQLite, source control, plugin configuration, or the same database as ciphertext.
- Generate a unique nonce for every encryption under a given key. Store algorithm/version, key version, nonce, ciphertext and authentication tag.
- Bind ciphertext to immutable context with AEAD associated data: connection ID, owner user ID, provider ID and credential purpose. This prevents ciphertext substitution across users/providers.
- Define key rotation, backup/restore and compromise-recovery procedures before production rollout. Re-encrypt records under a new key version without exposing plaintext to application logs.
- Never fall back to plaintext if the key service is unavailable. Fail closed and return a generic connection-unavailable error.

## Runtime authorization boundary

- Resolve the connection using authenticated user ID + plugin ID + explicit connection ID.
- Verify active status, provider identity, required scopes, token expiry and tool allowlist before launching or calling an MCP server.
- Pass only the selected user's decrypted token to the child process environment for that one invocation/session. Do not use process-global shared provider tokens in multi-user deployments.
- Keep MCP write-capable tools disabled. Before any write tool is enabled, require a separate approval record bound to user ID, connection ID, plugin ID, tool name, canonical argument digest, expiry and one-time execution state.
- Approval must be checked immediately before execution; replay, argument changes, account changes or expiry must invalidate it.

## Operational and web security

- Enforce HTTPS for OAuth redirects and callbacks outside local development.
- Protect connect/disconnect actions against CSRF; use SameSite session cookies and strict origin checks.
- Rate-limit authorization starts and callbacks. Make state one-time and short-lived.
- Redact authorization codes, access/refresh tokens, PKCE verifiers, state values and provider error payloads from logs and traces.
- Validate issuer, audience/client ID, redirect URI, token endpoint TLS and provider identity according to each provider's supported OAuth profile.
- Support refresh-token rotation with per-connection locking; atomically replace rotated credentials and detect reuse/revocation.
- Disconnect and account deletion must revoke credentials and invalidate active sessions/processes.

## Rollout sequence

1. Select the first provider and exact read-only tool scopes.
2. Select and configure the KMS/secret-manager integration and maintained AEAD library.
3. Add migrations and repository methods with owner-scoped access tests.
4. Implement OAuth state + PKCE + callback for one provider, with mocked token endpoint tests.
5. Add encrypted credential storage, key versioning and rotation tests.
6. Inject one user's credentials into a single MCP process and test cross-user isolation.
7. Only then connect the dashboard and enable read-only tools for that provider.
8. Review security and operational procedures before production.

## Explicit non-goals

This proposal does not enable OAuth, store tokens, add provider credentials, connect live MCP servers, or enable write tools. Those require provider selection, deployment key-management configuration, implementation and security tests.
