# Product specification

## Vision

A personal AI agent that turns natural-language requests into reliable, multi-step outcomes across the user's connected services.

## Users and primary jobs

- Individuals coordinating personal and professional work across many apps.
- Operators who want a single place to delegate, inspect and control automated work.

## Core capabilities

1. **Conversation:** text-first interaction; voice is a later channel using the same conversation/task API.
2. **Task orchestration:** clarify missing inputs, create a plan, track step state, retry recoverable failures and summarize outcomes.
3. **Tool integrations:** discoverable connectors with typed input/output schemas, scoped credentials and capability metadata.
4. **Policy and approvals:** risk-based controls before tool execution; user-configurable autonomy levels.
5. **Observability:** task timeline, tool calls, outcomes, errors, approvals and cost/latency metadata.
6. **Knowledge:** user-authorized files and connected data sources, with source attribution and access boundaries.
7. **Channels:** web first; mobile, Telegram and WhatsApp use the same backend contracts.

## Initial MVP

- User/task records and authenticated API.
- Create task from a text request.
- Planner interface returning a validated structured plan.
- Tool registry with a mock connector initially.
- Policy engine that can allow, deny or require approval.
- Sequential executor with bounded retries and idempotency keys.
- Append-only audit events.
- Minimal dashboard showing tasks and execution details.

## Non-goals for the first milestone

- Supporting every integration at launch.
- Unrestricted autonomous execution.
- Multi-agent complexity before a single-agent workflow is reliable.
- Premature microservices or event-streaming infrastructure.

## Success criteria

- A task can be created, planned, policy-checked, executed with a mock tool and inspected end-to-end.
- A disallowed or approval-required action never reaches the connector before policy resolution.
- Every attempted tool invocation produces an auditable event.
- Core orchestration tests run without external API credentials.
