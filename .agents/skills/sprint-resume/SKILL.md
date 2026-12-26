---
name: sprint-resume
description: Use when work already exists in sprintctl and the request is to continue, pick up, or resume an existing sprint item. Covers reservation checks, handoff behavior, and live-state verification before repo edits.
---

## Goal

Resume an already-registered sprint item from live `sprintctl` state without duplicating work, talking over another session's work, or losing knowledge that should flow into `kctl` later.

## Inputs

- A request to continue sprint work, pick up the next item, or resume an already-scoped brief.
- A loaded project DB environment via `.envrc` or exported `SPRINTCTL_DB`.
- The relevant sprint item, reservation, and recent event state.

## Steps

1. Confirm the work already exists in `sprintctl`. If it does not, stop and use `sprint-packet` instead.
2. Load the project DB first via `.envrc` or exported `SPRINTCTL_DB`.
3. Inspect live sprint, item, reservation, and event state before touching repo files:
   `sprintctl sprint show --json`, `sprintctl item list --sprint-id <id> --json`, `sprintctl item show --id <item-id> --json`, `sprintctl reservation list --item-id <item-id> --json`.
   If recovering after context loss, `sprintctl reservation list --all --json` shows what was reserved; reservations carry no recoverable credential.
4. Reserve the item:
   - `sprintctl reservation reserve --item-id <item-id> --actor <name> --session-id <session-id> --json`, and keep the returned reservation id.
   - Reservations are advisory: they have no token or lease, and an overlap is reported, not refused. They grant no authority.
   - If another session holds an active reservation and may still be working, do not edit repo files. Agree a handoff or pick different work.
   - If the work is continuing from that session, use `sprintctl reservation reassign --id <reservation-id> --actor <name> --session-id <session-id>`.
5. Use the harness-provided session id as `--session-id` (for Codex, `CODEX_THREAD_ID`). Use `sprintctl agent-protocol --json` when you need the exact command shapes.
6. Move the item to `active` before implementation when appropriate: `sprintctl item status --id <item-id> --status active --json`.
7. Record structured `sprintctl` events when design choices, resolved blockers, or reusable lessons occur. Use `decision` or `lesson-learned` types with `summary`, `detail`, `tags`, and `confidence` payload keys. The bar is met when any of these occur:
   - A design choice was made between two viable options
   - A blocker was resolved by a non-obvious fix
   - A pattern emerged that applies to other items or future sprints
   - A migration or schema decision was made
   - An integration failure revealed a wrong assumption
   Log immediately — context degrades fast, and retroactive logging at sprint close produces thin candidates.
8. If work pauses or changes hands, use `sprintctl reservation reassign` or `release`, then `sprintctl handoff --output <path>` when the next session also needs broader sprint context. Keep handoff artifacts local unless a tracked artifact was explicitly requested.
9. When implementation completes and verification passes, run `sprintctl item status --id <item-id> --status done --json`, then `sprintctl reservation release --id <reservation-id>`.
10. After material sprint-state changes, refresh the shared snapshot with `sprint-snapshot`.

## Output Contract

- Repo edits start only after overlapping work has been checked and the item is reserved.
- Item status, relevant events, and snapshot state stay aligned with the actual execution state.
- Knowledge-worthy lessons are recorded while context is hot.

## Do Not

- Do not pick the next task from docs when existing item state is available in live `sprintctl`.
- Do not work on an item another live session has reserved without a handoff.
- Do not treat a reservation, branch, worktree, or commit SHA as authority.
- Do not start implementation before reservation or handoff state is clear.
- Do not wait until sprint close to log a lesson that should become an event now.
