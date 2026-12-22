# Roadmap

## Milestone 0 — Product foundation
- [x] Define product direction and initial architecture.
- [x] Define autonomy and security guardrails.
- [x] Select and document the implementation stack after repository inspection (Python stdlib MVP).

## Milestone 1 — Safe vertical slice
- [x] Backend app and health endpoint.\n- [x] Optional OpenAI Responses API structured planner (mock tool only).
- [x] Minimal SQLite task/audit schema with an additive progress-column migration.
- [x] Validated task/plan contract (initial allowlisted mock actions).
- [x] Allowlisted mock connector.
- [x] Initial approval gate for high-risk mock actions.
- [x] Sequential executor with persisted progress; timeouts and durable idempotency still pending.
- [x] Unit, planner, migration, and HTTP task-lifecycle tests.

## Milestone 2 — First usable interface
- [x] Configurable per-user bearer tokens and user-scoped task API.
- [x] Optional username/password accounts with expiring sessions and dashboard sign-in (signup opt-in).
- [ ] Web chat/task submission.
- [x] Minimal dashboard with task history, audit details and approval action.
- [ ] Safe cancellation and retry controls.

## Milestone 3 — Real integrations
- [x] Initial per-user plugin marketplace catalog and MCP stdio JSON-RPC client primitives.\n- [ ] Connector authorization and encrypted secret storage.
- [ ] Start with one read-only and one reversible write integration.
- [ ] Connector contract tests, scopes and rate limits.
- [ ] Per-connector audit and revocation.

## Milestone 4 — Channels and scale
- [ ] Mobile client.
- [ ] Telegram and WhatsApp channel adapters.
- [ ] Voice input/output.
- [ ] Background workers and scheduling only when required by observed load.
- [ ] Operational metrics, tracing, backup and recovery exercises.

## Release gate

Do not enable unattended production execution until authorization, policy enforcement, approval binding, audit completeness, tenant isolation and recovery behavior have passing tests and have been reviewed.
