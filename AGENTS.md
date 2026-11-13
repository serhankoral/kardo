# Repository instructions

## Architecture guardrails

- Codex CLI/app-server is the primary AI engine. Do not implement a replacement agent loop or parse Codex terminal TUI output.
- Keep task, memory, routing, authorization, and token policy in Kardo's orchestration layer.
- Preserve original model catalogs when extending them. Discover model IDs and reasoning capabilities from the installed Codex version; never assume an unverified ID or context size.
- Do not edit the user's global Codex configuration, hooks, credentials, Obsidian vault, or application data.
- Bind local services to loopback. Never log secrets or tokens.
- User data must survive application upgrades and default uninstall.

## Implementation workflow

1. Read this file and the active `tasks/SPRINT-NN.md`.
2. Check the actual workspace and tool versions; do not infer availability from prior reports.
3. Implement only work whose sprint dependencies are complete.
4. Run the checks requested for the sprint and record exact results in `docs/progress.md`.
5. Do not mark a check successful unless it was run.
6. Do not install software system-wide, elevate privileges, enable paid services, use credentials, sign code, or publish/push without the required user approval.

## Quality

- Pin application dependencies and toolchains.
- Use argument arrays for subprocesses and timeouts for external processes.
- Keep migrations versioned and test upgrade paths before changing persistence contracts.
- Update module contracts, security notes, and ADRs when architecture changes.
