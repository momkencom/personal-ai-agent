# Roadmap

## Milestone 0 — Product foundation
- [x] Define product direction and initial architecture.
- [x] Define autonomy and security guardrails.
- [ ] Select and document the implementation stack after repository inspection.

## Milestone 1 — Safe vertical slice
- [ ] Backend app and health endpoint.
- [ ] Database schema and migrations for tasks, steps, approvals and audit events.
- [ ] Typed task/plan/policy contracts.
- [ ] Mock connector and capability registry.
- [ ] Policy engine with allow/deny/approval outcomes.
- [ ] Sequential executor with timeouts and idempotency.
- [ ] Unit and integration tests for the full task lifecycle.

## Milestone 2 — First usable interface
- [ ] Authentication and user-scoped task API.
- [ ] Web chat/task submission.
- [ ] Dashboard with task timeline and approval inbox.
- [ ] Safe cancellation and retry controls.

## Milestone 3 — Real integrations
- [ ] Connector authorization and encrypted secret storage.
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
