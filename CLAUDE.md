<!-- ergo-kit:start -->
## Workflow: Opus plans, cheaper models build

- `/plan <brief>`: Opus writes `plans/NNN-name.md` and picks a builder model for each task. `/plan revise <feedback>` updates it.
- `/build`: Haiku builds the plan in a fresh context and hands tasks marked `sonnet` or `opus` to those models.
- `/review`: Opus checks the build against the plan and adds fix tasks if needed.
- `/research <question>`: Opus scopes, Haiku reads the sources, and Opus writes a cited note in `research/`.
- A plan's Context map, Decisions, Interfaces and Out of scope are binding. Builders don't re-plan. They change only a plan's `Status:` line, its task checkboxes and its Implementation log, and record any deviation there.
- Guide: `.claude/KIT.md`.
<!-- ergo-kit:end -->

## Project rules

<!-- Stack, build/test/run commands, conventions. Keep it short: it's sent with every message. -->
