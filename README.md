# Personal AI Agent

An extensible, autonomous personal agent platform that can plan and execute multi-step work across connected applications and services.

## Product direction

- **Surfaces:** responsive web app, mobile apps, Telegram and WhatsApp.
- **Interaction:** text and voice conversations, plus an operations dashboard.
- **Integrations:** a connector system for third-party apps, APIs, files and databases.
- **Execution:** autonomous task planning and execution with explicit permission scopes, approval gates for high-impact actions, and auditable runs.

Autonomy is bounded by policy: destructive, financial, security-sensitive, externally visible, or otherwise high-impact actions must be gated according to configurable risk rules. Credentials are never exposed to the model or written to logs.

## Repository status

This repository is at its initial product-foundation stage. The first milestone is a small, testable vertical slice:

1. Accept a user task.
2. Produce a structured plan.
3. Validate requested tools against an allowlisted capability registry.
4. Execute safe steps through a tool adapter.
5. Record an immutable execution trace and pause for approval when policy requires it.

## Engineering principles

- Start with a modular monolith; split services only when scale or operational needs justify it.
- Prefer simple, typed interfaces and standard-library solutions where practical.
- Keep model providers and integrations behind adapters.
- Make permissions, policy checks, idempotency and audit logging first-class.
- Ship a working vertical slice before adding every channel or connector.

## Planned documentation

- [Product specification](docs/product-spec.md)
- [Architecture](docs/architecture.md)
- [Security and autonomy model](docs/security-and-autonomy.md)
- [Roadmap](docs/roadmap.md)

## Development

Development setup and runnable commands will be added with the first application scaffold. No production credentials should be committed to this repository.
