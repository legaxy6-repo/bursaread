# Kit guide: Opus plans, cheaper models build

Opus does the thinking: the plan, the review and the research synthesis. Cheaper models do the volume: building the code and reading sources. The plan file is the handoff, so each step can start fresh, on any device.

## 1. Commands

| Command | Model | What happens |
|---|---|---|
| `/plan <brief>` | Opus, effort high | Explores the code and writes `plans/NNN-name.md`: decisions, exact contracts, tasks with checks, and a builder model for each task. Asks first only if the answer would change what gets built |
| `/plan revise <answers or changes>` | Opus | Updates the newest plan (or the one you name) |
| `/build [plan]` | Haiku, in a fresh context | Builds the tasks marked `haiku` itself and hands tasks marked `sonnet` or `opus` to those models. Runs every check and the test plan |
| `/review [plan]` | Opus, in a fresh context | Runs the code and its edge cases, and checks it against the plan. Writes a verdict and fix tasks (R1, R2, …) into the plan |
| `/research <question or view>` | Opus leads, Haiku reads | Opus splits the question, parallel Haiku researchers read sources, and Opus writes a cited note in `research/` |
| `/ergo-plan`, `/ergo-revise` | Amazon Ergo (optional) | Same plan format, billed to AWS instead of your Claude limits. Setup: `.ergo/README.md` |

## 2. A project, step by step

```
/plan Add CSV export to the report page
  → read the plan's Key decisions: this is where you learn the design
/plan revise use your defaults        (only if it asked questions)
/build                                → Haiku builds; status: built
/review                               → Opus checks; status: done, or fixes-needed
/build                                → only if the review added fix tasks
commit
```

- **Plan in one session, build anywhere.** `/build` and `/review` run in their own fresh context, so they don't pay to re-read your planning chat. You don't need `/clear` first.
- **If a build stops,** it says why. Fix the plan with `/plan revise …` rather than editing code by hand, then run `/build` again. It resumes at the first unticked task.
- **Big project?** Break it into several plans of 3–8 tasks each, and build and review one plan before planning the next. Plans with more than about 10 tasks drift.

## 3. Research

```
/research What is driving the AUD this quarter?
/research View: gold outperforms equities if real yields fall in 2027
```

- Personalise it in `research/PROFILE.md`: what you follow, your home market and currency, sources you trust, and how you like answers.
- Each note records its as-of date and sources. Notes build up in `research/`, and later runs read the earlier ones first.
- If you state a view, it researches the strongest case for and against it.
- A plan can cite a research note, so `/research` first and `/plan` second works well for anything new to you.

## 4. Why each job goes to that model

From a test on 2026-12-06 with a small Python CLI, using hidden tests the planners never saw. Costs are API-equivalent: your subscription covers them, but they're the best guide to how fast each step uses your limits.

| Step | Measured | So |
|---|---|---|
| Opus plan | $0.32–0.53 per feature, plus about $0.20 per revision | Opus planning is the most expensive step. Give it clear briefs, so it doesn't need a revision round |
| Haiku build | $0.01–0.03. 7 of 7 builds passed every hidden test, from Opus plans and from Ergo plans | A precise plan is enough for Haiku, so it's the default builder |
| Sonnet build | $0.27–0.29, about 10× Haiku. 2 of 2 passed, the same result | Use Sonnet only for tasks that need judgement the plan can't pin down |
| Opus review | $0.30 | It found a real bug (wrong weights when holdings nearly cancel out). The bug was in Opus's own plan, and a no-plan Opus build had it too |
| Opus building directly, no plan | $0.30, all hidden tests passed | For small changes, planning first costs more than just asking Opus |
| Research, one question | about $1.00 for 22 sources (before source caps were added) | Researchers now stop once two sources agree |

Model prices per 1M tokens (input/output): Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50 (up to 100K-token prompts). Anthropic doesn't publish how each model counts against subscription limits.

## 5. When not to use the full flow

| Situation | Do this instead |
|---|---|
| A small fix, or one or two files | Just ask Opus. A plan plus a review costs about 3× a direct build |
| A medium change you want Opus to design without writing a plan file | `/model opusplan`: built into Claude Code. Opus works in plan mode, then Sonnet carries out the plan |
| A cheap model gets stuck in the middle of a task | `/advisor opus` (experimental): Sonnet or Haiku consults Opus at key moments. Subagents use it too |
| Anything large, unfamiliar, risky, or that you want to learn from | The full `/plan` → `/build` → `/review` flow |
| Your Claude limits are running low | `/ergo-plan` (AWS-billed) for the plan, then `/build` on Haiku |

## 6. Settings

The model and effort for each step are in the frontmatter of each file. Change them there.

| Step | File | Default |
|---|---|---|
| Plan | `.claude/skills/plan/SKILL.md` | `model: opus`, `effort: high` |
| Build | `.claude/skills/build/SKILL.md`, `.claude/agents/builder.md` | `model: haiku`, `effort: medium` |
| Review | `.claude/skills/review/SKILL.md`, `.claude/agents/reviewer.md` | `model: opus`, `effort: medium` |
| Research | `.claude/skills/research/SKILL.md`, `.claude/agents/researcher.md` | Opus `high` leads; Haiku `medium` reads |
| Planning rules, used by Opus and Ergo alike | `plans/_RULES.md` | |
| The plan format | `plans/_TEMPLATE.md` | |

See your usage with `/usage`. Its plan breakdown shows which skills and subagents used it.

## 7. Using the kit in a project

- **New project:** on GitHub, open this repo and choose **Use this template**. This works from a phone browser too. "Template repository" has to be switched on once in the repo's Settings.
- **Existing project, on a computer:** `bash /path/to/ergo-claude/install-kit.sh /path/to/project`. Add `--with-ergo` for the Ergo planner.
- **Existing project, on a phone:** in a cloud session on that project, say *"add the repo legaxy6-repo/ergo-claude, run its install-kit.sh on this project, then commit"*.
- **Update the kit:** re-run `install-kit.sh` from the latest version of this repo. It never touches your plans, your research notes, your `research/PROFILE.md`, your own skills or agents, or your project rules in `CLAUDE.md`.
- **Public repos:** delete `research/PROFILE.md` there, or keep it generic.

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| The commands don't show up | Check that `.claude/skills/` is committed and that you started Claude Code in the project root |
| `/build` stops at the gate check | Answer the plan's open questions with `/plan revise …` |
| A check fails twice and the build stops | Read its report. Usually the plan is wrong, so use `/plan revise …`, or set that task's `Builder:` to `sonnet` |
| The review keeps finding problems in the plan's own code | Raise `effort` in the plan skill, or ask `/plan` to give the algorithm and leave the code to the builder |
| Research cites thin sources | Add better sources to `research/PROFILE.md`, or ask a narrower question |
