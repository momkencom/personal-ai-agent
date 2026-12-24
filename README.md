# Personal AI Agent

A minimal, dependency-free task API and browser console for the first agent execution slice.

## Run
Requires Python 3.10+; no third-party packages.

    python -m unittest -v
    python agent.py

## Browser console
Open http://127.0.0.1:8000 after starting the server. The dashboard creates mock tasks, can request a structured plan from the OpenAI Responses API, lists recent tasks, displays audit events and lets you approve a pending simulated notification. It intentionally uses no frontend framework.\n\n## API\n- GET / — browser task console.\n- POST /tasks/plan — JSON body: {"request":"..."}; requires OPENAI_API_KEY.\n- POST /tasks — JSON body: {"request":"...","steps":[{"tool":"mock","action":"echo","arguments":{}}]}
- GET /health — process health check.\n- GET /tasks — list tasks.
- GET /tasks/{id} — task and audit events.
- POST /tasks/{id}/approve — approve the exact pending high-risk action.\n- POST /tasks/{id}/cancel — cancel a task paused for approval.

The mock connector supports echo (automatic) and notify (approval-gated simulation; it sends nothing). The AI planner currently plans only these mock actions; real connectors are not yet available. SQLite stores tasks and append-only audit events, including the next uncompleted step so approval resumes do not replay completed work. Set AGENT_DB and PORT to override defaults. Set AGENT_API_TOKEN for a single local-development bearer token. For multiple users, set AGENT_USER_TOKENS to a JSON object mapping bearer tokens to stable user IDs, for example `{"token-for-alice":"alice","token-for-bob":"bob"}`. When AGENT_USER_TOKENS is set it takes precedence over AGENT_API_TOKEN; every API request must then provide a configured token. Tasks are scoped to the authenticated user, and existing rows migrate to the `local` owner. Keep these tokens in environment secrets, never commit them. Set OPENAI_API_KEY to enable AI planning and OPENAI_MODEL to choose the model (defaults to gpt-6.3-astra).

## Security boundary
The server binds to localhost. Do not expose it publicly: per-user authentication, tenant isolation, encrypted connector credentials and production adapters are not implemented. AGENT_API_TOKEN is only a shared local-development gate, not multi-user authentication. High-impact actions must remain approval-gated when real adapters are added.


## Optional account mode

For real username/password accounts, set `AGENT_AUTH_MODE=accounts`. Set `AGENT_ALLOW_SIGNUP=1` only while accepting new registrations; otherwise existing users can still sign in but public signup is disabled. Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes (600,000 iterations), never plaintext. Successful registration/login returns a random bearer session token; only its SHA-256 hash is stored in SQLite. Sessions expire after 12 hours by default; `AGENT_SESSION_TTL` can set a value from 5 minutes to 30 days. The dashboard keeps the session token in tab-scoped session storage.

Account mode takes precedence over legacy static tokens. Existing tasks retain the `local` owner and are not automatically assigned to newly registered accounts. Sign-in is throttled after five failed attempts for the same username and client IP within 15 minutes. There is no password reset, email verification, MFA, distributed rate limiting, or account recovery yet. Keep the service on localhost until those deployment controls are added and reviewed.

## Plugin marketplace (MCP foundation)

The authenticated API exposes a small built-in catalog at `GET /plugins`, and
per-user install state at `GET /plugins/installed`. Install or remove catalog
entries with `POST /plugins/{id}/install` and
`POST /plugins/{id}/uninstall`. The initial catalog includes Gmail, GitHub,
Google Calendar and Slack. Installation records a user's choice only; it does
not authorize an external account or start a server.

`mcp_client.py` provides newline-delimited JSON-RPC primitives for MCP
initialize, tools/list and tools/call over caller-owned stdio streams. A
trusted administrator must configure and launch each MCP server. Never accept
server commands, environment variables or credentials from marketplace
install requests. OAuth, encrypted per-user credentials, server lifecycle,
tool approval policies and live provider connections are not yet implemented.


### Administrator-managed MCP server registry (configuration only)

The MCP registry loader accepts trusted deployment configuration through `AGENT_MCP_SERVERS`. It does not read commands or credentials from marketplace install requests. Each server command is an argument array (never a shell command string), and each child environment variable maps to the name of a variable already present in the agent process environment. Secret values are not stored in SQLite.

Example (replace commands and provide the referenced environment variables in the deployment environment):

```json
{
  "github": {
    "command": ["npx", "-y", "@modelcontextprotocol/server-github"],
    "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": "AGENT_GITHUB_TOKEN"}
  }
}
```

The registry loader validates and resolves configuration only. `mcp_process.py` can start one trusted stdio server with `shell=False`, a 1 MiB response-line limit, a bounded eight-message reader queue, and a configurable response timeout capped at 300 seconds. It validates child environment names and values, prevents child configuration from overriding `PATH`, and performs deterministic shutdown; it discovers tools and permits calls only when a tool is explicitly annotated read-only. It is a library primitive, not wired to HTTP or marketplace installs. Do not configure untrusted commands. Per-user OAuth, encrypted credentials, write approvals and live provider integrations remain unimplemented.


### MCP tool API (shared credentials opt-in)

The authenticated API can discover tools for an installed plugin with
`GET /plugins/{id}/tools`, and call a tool with
`POST /plugins/{id}/tools/call` using
`{"tool":"tool_name","arguments":{}}`. Both endpoints verify that the
requesting user installed the plugin. Calls fail closed unless the MCP server
marks the selected tool with `annotations.readOnlyHint=true`; write tools are
not executable through this API.

**Important:** the current registry resolves credentials from the agent
process environment, so those credentials are shared by every user who installs
the plugin. HTTP access to this mode is disabled by default. An operator must
explicitly set `AGENT_MCP_ALLOW_SHARED_CREDENTIALS=1` to enable it, and should
only do so for a trusted single-tenant deployment. This is not per-user OAuth
or tenant isolation at the external provider. Do not enable it for a public or
multi-tenant service. Each API request starts and closes its MCP process; no
persistent process pool is maintained.
