# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

One individual using a Windows desktop locally. The Sprint 01 first-run surface prioritizes checking backend and tool availability.

## Product Purpose

Kardo is a local-first desktop application for organizing AI-assisted development work. Success means the user can coordinate durable tasks and supporting project context from one application while retaining control of permissions and local data.

## Positioning

Codex CLI's supported app-server is the primary AI execution engine. Kardo owns orchestration, task state, authorization, routing, budgets, memory, and the desktop experience.

## Operating Context

The first target is Windows 11 x64. The user works in a local project workspace with a per-user Kardo data directory. Optional local services and providers may be unavailable and must be reported clearly.

## Capabilities and Constraints

- Local FastAPI services bind to loopback and require a per-run desktop-to-backend token.
- SQLite stores application state with versioned migrations and WAL mode.
- The System Doctor reports observed tool availability without installing or changing tools.
- Codex's built-in model catalog is preserved; model IDs and capabilities are discovered from the installed Codex version.
- The user-global Codex configuration, credentials, hooks, and Obsidian vault remain outside setup changes.
- The first desktop screen focuses on local backend and tool status. The task-management flows arrive in later sprints.

## Brand Commitments

The product name is Kardo. No visual identity, logo, typography, or color system is established yet.

## Evidence on Hand

Repository architecture, security, and module-contract documents plus the versioned Codex 0.167.2 app-server protocol schemas are available. There are no supplied testimonials, usage metrics, customer claims, or production assets; do not invent any.

## Product Principles

- Keep core work local-first and user-controlled.
- Keep authorization and orchestration in Kardo, outside model output.
- Report actual system state without mutation or unsupported claims.
- Keep user data across upgrades and the default uninstall path.
