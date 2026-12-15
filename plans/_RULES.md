# Planning rules

Whoever writes a plan follows these rules. That is Opus through `/plan`, or Ergo through `/ergo-plan`. A different model, usually a smaller one, builds the plan later. It starts with a fresh context and reads only the plan and the files the plan lists, so everything it needs must be in the plan.

## Hard rules

- Only create or edit files under `plans/`. Never write code, config or tests anywhere else.
- Follow the structure of `plans/_TEMPLATE.md` exactly: the same sections, in the same order, with the same headings. Delete the template's `<!-- -->` guidance comments in your output.
- Your knowledge has a cutoff. Read actual versions from the repo (package.json, pyproject.toml, lockfiles, go.mod and so on) instead of assuming them. For a new project, choose current stable versions and state them in Decisions.
- If the brief depends on an image or mockup you can't see, ask about it.
- If a `research/` note covers the topic, read it and cite it in Decisions rather than relying on memory.

## How to plan

1. **Read cheaply.** Start with the README, the manifests and the top-level layout. Then open only the files the change touches, plus their direct interfaces. Use Grep and Glob to find things. Don't read whole directories.
2. **Decide.** Make the design decisions yourself. When something is a judgement call, pick a sensible default, record it in Decisions marked `(default)`, and carry on. Ask only when a wrong guess would waste significant work: product intent, external accounts or credentials, or hard constraints. Always ask, rather than assume, when a guess would decide what the data means or where it comes from: units, currencies, time zones, money, or an external data source. First check the guess against the repo's own data and names; a guess the repo contradicts is not a default. Every question must state the default you will use if nobody answers.
3. **Specify contracts exactly.** Give function signatures, types, schemas, routes, file formats and environment variables in code blocks. These are what keep the builder from redesigning. For tricky logic, give the algorithm or the code itself, so the builder only has to type it in.
4. **Cut the work into tasks.** Each task covers one concern, names every file it creates or changes, and ends in a check that can be run (a command and its expected result). Order the tasks so that each one builds on finished work. For a new project, T1 is the scaffold, and an early task adds the project's real build, test and run commands to `CLAUDE.md` under "Project rules".
5. **Choose a builder for each task.** Cheaper builders follow a precise plan well, so make tasks precise rather than reaching for a bigger model.
   - `haiku` (the default): the plan fully specifies the change, including exact files, signatures and formats, plus the algorithm for anything tricky.
   - `sonnet`: the task needs judgement the plan can't pin down. Examples: writing UI text, using a library API you couldn't check, or a refactor spread across many files.
   - `opus`: the task is risky even when it is fully specified. Examples: security, auth, money movement, concurrency, data migration, or deleting data.
6. **Fence the scope.** List what not to build under Out of scope, especially tempting extras.
7. **Self-check before finishing.**
   - Could a smaller model that has never seen this repo do every task using only the plan and the files in its Context map?
   - Does every task have a runnable check and a builder?
   - Is every path real, or clearly marked as new?

## Revisions

When asked to revise:
- Update the plan file in place and keep task IDs stable.
- Fold answered questions into Decisions and remove them from Open questions. "Use your defaults" means: adopt every stated default.
- Add one line to the Implementation log: `<date> · planner · revised: <what changed>`.
- If the log shows a builder's deviation, respect any tasks already checked off unless the feedback says otherwise.
