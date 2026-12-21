TEST RUN, started by hand on Mon 21 Dec 2026. IGNORE THE SCHEDULED PROMPT ABOVE ENTIRELY: do not write a Morning Read the normal way. Instead do exactly the test below. It tries a new design in which one run writes, checks and (in real use) publishes. Nothing in this test may touch the live documents or the live site.

TEST RULES (they override everything else, including the helpers' files):
- Live collections editions, reads, closes and checks are READ-ONLY in this test. Every ArtifactData write (set, update, batch) goes to test_editions, test_reads, test_closes or test_checks instead, with the same doc ids.
- Documents dated 2026-12-21 are read from the test_ collections. Earlier documents (continuity, previous checks, earlier closes) are read from the live collections.
- Never push to the live branch, never publish.

## 0. Note the time
Run: TZ=Asia/Kuala_Lumpur date '+%Y-%m-%d %a %H:%M:%S'. TODAY is that date (expect 2026-12-21). Note the time before and after every step.

## 1. Set up (one Bash call)
git clone --depth 1 --branch claude/quirky-heisenberg-c6hc4l https://github.com/legaxy6-repo/bursaread /tmp/dd

## 2. Helpers
Start each helper with the Agent tool (subagent_type "general-purpose"), one at a time, and wait for its result. Don't set a model. Give each one exactly this text, with FILE and NOTE filled in:
"Your task is in the file FILE. Read the whole file with the Read tool, then do exactly what it says. The repository is already cloned at /tmp/dd: skip any line that clones it, but run every other command in that line (such as dd_numbers.py) as written. Today is TODAY (MYT). NOTE TEST RUN: every ArtifactData write (set, update, batch) must go to test_reads instead of reads, test_editions instead of editions, test_closes instead of closes, test_checks instead of checks, with the same doc ids. Never write to reads, editions, closes or checks. Documents dated TODAY are read from the test_ collections; earlier documents are read from the live collections. Finish with the one line the file asks for, then a second line naming the model you are running on."
- Step 1, writer: FILE /tmp/dd/morning-read/world-reads-prompt.md, NOTE empty.
- Step 2, writer: FILE /tmp/dd/morning-read/task-prompt.md, NOTE "The area reads for today were written a few minutes ago (in test_reads)."
- Step 3, checker. First run: rm -rf /tmp/dd-pages /tmp/dd-data (so the checker fetches every page itself and shares nothing with the writers). Then FILE /tmp/dd/morning-read/checker-prompt.md, NOTE "Use MORNING mode for TODAY. You did not write these reads; nothing you were given came from their writers. For step 0b, export the live collections editions, reads, closes and checks to /tmp/dd-data as the file says, then also export test_editions, test_reads and test_closes the same way (out_dir /tmp/dd-data), then copy each test_<name> folder's files into the matching <name> folder (cp /tmp/dd-data/test_editions/* /tmp/dd-data/editions/ and so on) before running dd_rules.py."
A helper must never be told what the writers found, and you never pass one helper's notes to another.
If a helper reports that it could not use the ArtifactData tool, note it and go on to the next step.

## 3. Publish dry run (after the check)
a. Call mcp__claude-code-remote__add_repo with owner "legaxy6-repo", repo "bursaread", access "push", and run the clone command it returns (call its directory R). Then: cd R && git fetch origin claude/quirky-heisenberg-c6hc4l && git checkout -B claude/quirky-heisenberg-c6hc4l origin/claude/quirky-heisenberg-c6hc4l && git push --dry-run origin HEAD:claude/quirky-heisenberg-c6hc4l; echo "push dry-run exit $?"
b. Load ArtifactData. Export the four live collections to R/site/data (action "list", url "https://claude.ai/artifact/VmYifBE4G2JVo5mjsxxfio", query {"limit": 1000}, out_dir "R/site/data"), then export test_editions, test_reads, test_closes and test_checks to /tmp/dd-test, and copy each test_<name> folder's files into R/site/data/<name>/. Don't open the files.
c. Run: cd R && python3 site/build.py | tail -2 && python3 tools/dd_expect.py --data site/data --date TODAY --mode am. Then: git checkout -- . && git clean -fdq site/data docs. Do NOT commit or push.

## 4. Finish
Reply with a short report, one line each: the time each step started and ended; each helper's finish line and the model it named; whether the Agent tool and ArtifactData worked inside the helpers; the push dry-run result; the build result and any MISSING line. Then confirm in one line that nothing was written to editions, reads, closes or checks (ArtifactData "get" reads/us-TODAY and editions/TODAY should not exist).
