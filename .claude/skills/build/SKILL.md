---
description: Build a plan in a fresh context with cheaper models. Haiku does the haiku tasks and hands sonnet and opus tasks to those models. Running it counts as approving the plan.
argument-hint: "[plans/NNN-name.md]  (default: newest plan)"
disable-model-invocation: true
context: fork
agent: builder
background: false
model: haiku
effort: medium
---

Build the plan `$ARGUMENTS`. If that is empty, build the highest-numbered `plans/NNN-*.md`.

The plan is the contract. The planner has already explored the code and made the design decisions, so your job is precise building. You start with no conversation history: everything you need is in the plan and the files it lists.

1. **Gate check (read only the plan).** Stop and report, without changing anything, if any of these is true:
   - section 8 "Open questions" contains anything other than `None.`;
   - a task has no Check;
   - `Status:` is `done`.

   In that case, suggest `/plan revise <what to fix>`. Don't fix the plan yourself.
2. **Start.** Set `Status:` to `in-progress`.
3. **Load context.** Read the files in section 2 "Context map", and nothing else unless a task needs it.
4. **Build every unchecked task in order:** section 5 first, then any R tasks in section 10.
   - **Builder `haiku`, or no builder given:** do it yourself. Make the change and run its Check. Tick the box (`- [x]`) only if the check passes.
   - **Builder `sonnet` or `opus`:** hand the task to a `builder` subagent, setting the Agent tool's `model` to that builder. Consecutive tasks with the same builder go to the same subagent. Use this prompt: "Do only tasks <IDs> of <plan path>. Read the plan's sections 2, 3, 4 and 7 and those tasks. For each task: make the change, run its Check, tick its box if the check passes, and log any deviation in section 9. Don't delegate. Report in three lines." When it returns, confirm the boxes are ticked before you continue.

   Follow the Decisions, Contracts and Out of scope exactly. If something in the plan is wrong or blocks you:
   - when the fix is small and obvious, make it and add a line to section 9 (`<date> · T<n> · <deviation> · <reason>`);
   - otherwise, stop and report.

   If a check fails twice, stop and report. Never weaken a check or a test to make it pass.
5. **Finish.** Run every command in section 6 "Test plan". When everything passes, set `Status:` to `built`.
6. **Report in 8 lines or fewer:** tasks done and which model did each, check and test results, deviations, and anything the user has to do. End with: `Next: /review (Opus checks the build), then commit.`

Rules:
- Don't add features, refactors, comments or docs that the plan doesn't ask for.
- Don't redesign.
- Don't re-read files you've already read.
- Never commit.
