# Architecture

## Initial shape

Use a modular monolith with clear internal boundaries. Keep one deployable backend and one web client until independent scaling is justified.

```text
Web / Mobile / Telegram / WhatsApp
              |
         Channel API
              |
     Auth + Conversation API
              |
        Task Orchestrator
        /      |       \
    Planner  Policy   Executor
       |       |         |
   Model API   |    Connector Registry
               |         |
          Approval    Tool Adapters
               \         /
              Audit Events
                   |
              Persistence
```

## Backend modules

- **API:** request validation, authentication context and channel-neutral endpoints.
- **Tasks:** task lifecycle and orchestration.
- **Planner:** converts requests into a typed plan; it cannot execute tools directly.
- **Policy:** evaluates actor, connector, action, data scope and risk; returns allow/deny/approval.
- **Executor:** runs approved steps, enforces timeouts/retries/idempotency and captures results.
- **Connectors:** adapters with declared capabilities and JSON-schema-like input/output contracts.
- **Audit:** append-only records for plans, policy decisions, approvals and tool outcomes.
- **Knowledge:** retrieval from explicitly connected sources, enforcing source-level permissions.
- **Channels:** thin adapters; business logic remains in the core API.

## Key contracts

A task has an owner, request, status, plan version, timestamps and correlation ID.

A plan is structured data: ordered steps, connector/action identifiers, validated arguments, dependencies and expected effects. Treat model-generated plans as untrusted input.

A policy decision is one of `allow`, `deny` or `require_approval`, with a reason and policy version.

A tool invocation records the exact capability, sanitized arguments, idempotency key, start/end time, result summary and outcome. Secrets and sensitive payloads must be redacted.

## Execution lifecycle

```text
received -> planning -> planned -> policy_check
                                  | allow -> running -> succeeded/failed
                                  | approval -> waiting_approval -> running
                                  | deny -> blocked
```

Each step is checked immediately before execution. Re-check policy when permissions or connector scopes change. Do not assume a previously approved plan remains safe after edits.

## Persistence

Start with a relational database for users, tasks, plans, approvals, connector metadata and audit events. Keep audit events append-only at the application layer. Use migrations and explicit transaction boundaries.

## Model boundary

The model may propose plans and interpret tool results. Deterministic application code owns authorization, policy decisions, schema validation, idempotency and execution. Never place raw provider credentials in prompts.
