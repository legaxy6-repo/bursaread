---
description: Research a question or test a view. Opus scopes it, Haiku researchers read sources in parallel, and Opus writes a cited note in research/.
argument-hint: "<question, topic, or a view to test>"
disable-model-invocation: true
model: opus
effort: high
---

Question: $ARGUMENTS

If the question is empty, ask what to research and stop.

You lead the research. You do the thinking; `researcher` subagents (Haiku) do the reading. Nothing in the final note may come from your memory or theirs: every figure and factual claim needs a source and a date. Your knowledge has a cutoff, and models state remembered figures confidently even when they are wrong.

1. **Context.** Read `research/PROFILE.md` if it exists; it has the user's interests, sources and style. Grep `research/` for earlier notes on this topic, and build on them instead of starting over.
2. **Scope.** Restate the question in one line. If it states a view ("X will…", "I think…"), research the strongest case for it and the strongest case against it. Split the question into 1–4 sub-questions that evidence can answer: one for a single fact, more only for broad questions. Each researcher costs usage, so don't split what one search can answer. For each sub-question, say what evidence would answer it: a data series, a primary document, a market price.
3. **Gather.** Launch one `researcher` subagent per sub-question, all in the same message, so they run in parallel. Give each one its sub-question, the evidence that would answer it, today's date, and the preferred sources from the profile.
4. **Check.** Read their findings and note:
   - conflicts between sources;
   - stale data, with how old it is;
   - claims that rest on a single weak source.

   If a gap matters, run one more targeted round. Run at most one extra round.
5. **Write** `research/YYYY-MM-DD-<slug>.md` in the project root. Keep it under 900 words, because the evidence table carries the detail. Then check that the file exists with Glob `research/*.md`.

```
# <question>
As of <date> · Confidence: <high | medium | low> · Sources: <n>

## Bottom line
<3–5 sentences. Keep fact, consensus and judgement visibly separate.>

## Evidence
| Claim | Figure | Source (publisher, date) | As of |
|---|---|---|---|

## For and against
<Only when testing a view: the strongest case each way.>

## Uncertain or contested

## What would change this
- <an observable signal, and where to watch it>

## Explainer
<Only for a mechanism the profile says the user is learning: 2–4 plain sentences.>

## Sources
1. <title> — <publisher>, <date> — <url>
```

6. **Reply** with the bottom line (5 lines or fewer), the confidence, and the note's path. Don't paste the whole note.
