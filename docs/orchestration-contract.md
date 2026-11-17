# Orchestration and planner contract

## State model

`planning -> awaiting_approval -> ready -> running -> completed|failed|blocked`

An invalid planner result moves `planning -> blocked`. Starting a run is idempotent for an existing run. Task dependencies must be complete before planning begins. Steps may refer only to other steps in the same plan and the dependency graph must be acyclic.

## Local API

- `POST /api/tasks/{task_id}/orchestration/start` starts the planner state for a queued task.
- `POST /api/tasks/{task_id}/plans` accepts `{ "output": { ... } }` from the planner boundary.
- `GET /api/tasks/{task_id}/orchestration` returns current run and validated plan state.

The plan object accepts only `title`, `summary`, and `steps`. Each step accepts only `id`, `title`, `description`, `kind` (`inspect`, `change`, `test`, `review`), and `depends_on`. Permission, capability, tool, command, or path fields are rejected. The backend stores only the reason code for invalid output, not its payload.

## Approval and execution boundary

A valid plan is stored as `validated` and waits for a user-issued, one-use `ADMIN` approval scoped to `plan.approve`, the exact plan ID, and its digest. Consuming this approval only changes the plan/run to `approved`/`ready`; it does not authorize execution or change the task status. Execution still requires the separate `task.execute` approval and TaskService lease. The orchestrator tracks execution only after that lease exists and finishes only after TaskService records a terminal state.

The API does not expose a model-facing approval or execute endpoint. Planner output is treated as untrusted even when submitted through the authenticated local boundary. No model call is made by these endpoints.
