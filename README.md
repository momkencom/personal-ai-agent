# Personal AI Agent

A minimal, dependency-free first backend slice for planning and executing tasks.

## Run
Requires Python 3.10+; no third-party packages.

    python -m unittest -v
    python agent.py

## API
- POST /tasks — JSON body: {"request":"...","steps":[{"tool":"mock","action":"echo","arguments":{}}]}
- GET /health — process health check.\n- GET /tasks — list tasks.
- GET /tasks/{id} — task and audit events.
- POST /tasks/{id}/approve — approve the exact pending high-risk action.

The mock connector supports echo (automatic) and notify (approval-gated simulation; it sends nothing). SQLite stores tasks and append-only audit events, including the next uncompleted step so approval resumes do not replay completed work. Set AGENT_DB and PORT to override defaults.

## Security boundary
The server binds to localhost. Do not expose it publicly: authentication, tenant isolation, encrypted connector credentials, real model planning and production adapters are not implemented. High-impact actions must remain approval-gated when real adapters are added.
