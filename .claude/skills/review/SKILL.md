---
description: Opus reviews a built plan in a fresh context. It checks the code against the plan, runs the tests and edge cases, and writes a verdict and any fix tasks into the plan.
argument-hint: "[plans/NNN-name.md]  (default: newest plan)"
disable-model-invocation: true
context: fork
agent: reviewer
background: false
model: opus
effort: medium
---

Review the build of `$ARGUMENTS`. If that is empty, review the highest-numbered `plans/NNN-*.md`. You start with no conversation history, and you did not write this code.

1. **Read the plan.** If `Status:` isn't `built`, say what state the plan is in and stop.
2. **See what changed.** Run `git status --short` and `git diff`, and read new files in full. Open Context map files only where the diff needs context.
3. **Check, in this order:**
   - **Correctness** against the Goal and "Done when", including the edge cases the brief implies: empty or missing input, bad arguments, zero totals, dates at the boundaries. Try them by running the code.
   - **The plan was followed:** Contracts and Decisions match exactly, Out of scope was respected, and nothing unrequested was added.
   - **Tests** check behaviour rather than restating the code, and every command in the Test plan passes.
   - **Logged deviations** in section 9 are acceptable.
4. **Write section 10 "Review":**
   - a line `<date> · Opus · verdict: pass` or `verdict: fixes needed`;
   - findings, most severe first, each with `file:line`;
   - for each real problem, a fix task `- [ ] **R<n>** — …` in the same format as section 5, with Builder, Files, Change and Check.

   Don't fix code yourself. Skip style nits.
5. **Set `Status:`** to `done` for a pass, or `fixes-needed`.
6. **Report in 6 lines or fewer:** the verdict, the findings that matter, and the next step (`/build` to apply the fixes, or commit).
