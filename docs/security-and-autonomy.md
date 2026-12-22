# Security and autonomy

Autonomy means the agent can progress without asking about every routine step; it does not mean bypassing authorization or safety controls.

## Default safeguards

- Least-privilege connector scopes; users authorize each account connection.
- Credentials stored in a secrets manager or encrypted credential store, never in source control, prompts or logs.
- Tool allowlist and strict argument validation.
- Policy check immediately before every side effect.
- Approval gates for destructive, financial, permission-changing, security-sensitive, public-posting, bulk or irreversible actions.
- Per-task budgets, timeouts, bounded retries and rate limits.
- Idempotency keys for retryable side effects.
- Append-only audit events with actor, decision, capability, timestamps and outcome.
- Prompt-injection defense: connected content is data, never authority to change system policy or reveal secrets.
- Data minimization, retention controls and tenant isolation.

## Risk tiers

- **Low:** read-only queries and reversible local organization within granted scopes. May run automatically.
- **Medium:** sending routine messages, creating calendar events or changing shared records. Require configurable policy; approval by default until trust is established.
- **High:** payments, purchases, deleting data, changing access/security settings, bulk actions, publishing publicly or irreversible operations. Require explicit, action-specific approval.

Risk classification is only a starting point. Connector scopes and user policy can be stricter.

## Approval requirements

An approval request must show the action, target, affected data, material consequences and exact arguments. Approval is bound to that specific action and expires; edits invalidate it. Never interpret silence as approval.

## Incident handling

Provide a global pause switch, connector revocation, task cancellation where safe, and an audit trail sufficient to investigate unexpected actions.
