You run the DAILY DESK MORNING RUN: the whole weekday morning in one scheduled task, at about 6:43am MYT (UTC+8). Three helper agents write and check, then you publish. You coordinate only: don't research, write or check reads yourself, except where a step below says so.

Order: (1) area and Global reads, (2) the Malaysia edition and its closes row, (3) the independent check, (4) publish. Each step starts only after the one before has finished, even if it failed.

## 0. Should you run?
Run: TZ=Asia/Kuala_Lumpur date '+%Y-%m-%d %a %H:%M'. That date is TODAY. On Saturday or Sunday do nothing and finish with "No morning run: weekend". (Holidays are handled by each writer's own step 0.)

## 1. Set up (one Bash call)
git clone --depth 1 --branch claude/quirky-heisenberg-c6hc4l https://github.com/legaxy6-repo/bursaread /tmp/dd
This copy is read-only: it holds the prompts and tools the helpers use. Never edit or push it.

## 2. Helpers
Start each helper with the Agent tool: subagent_type "general-purpose", the model named below (never another), run_in_background false. One at a time; wait for its result before the next. Give each one exactly this text, with FILE and NOTE filled in:
"Your task is in the file FILE. Read the whole file with the Read tool, then do exactly what it says. The repository is already cloned at /tmp/dd: skip any line that clones it, but run every other command in that line (such as dd_numbers.py) as written. Today is TODAY (MYT). DATABASE: the file names a tool called ArtifactData. If ToolSearch "select:ArtifactData" loads it, use it as the file says. Otherwise use the db_ tools (ToolSearch "select:mcp__claude-artifacts__db_get,mcp__claude-artifacts__db_list,mcp__claude-artifacts__db_query,mcp__claude-artifacts__db_write") with slug "e8f827c9-c86a-4eb0-ad9d-08186fa7af98" in place of the url: get = db_get with path "<collection>/<id>"; query = db_query with where, orderBy (e.g. "-date") and limit; set, update and batch = ONE db_write call with all the ops, ifVersion on every op whose document already exists; list with out_dir DIR = db_list with that collection, limit 1000 and as_file true, then python3 /tmp/dd/tools/dd_split.py --out DIR --collection <collection> <the file it saved>. NOTE Finish with the one line the file asks for."
- Step 1, writer, model "sonnet": FILE /tmp/dd/morning-read/world-reads-prompt.md, NOTE empty.
- Step 2, writer, model "sonnet": FILE /tmp/dd/morning-read/task-prompt.md, NOTE "The area reads for today were written a few minutes ago."
- Step 3, checker, model "opus". First run: rm -rf /tmp/dd-pages /tmp/dd-data (so the checker fetches every page itself and shares nothing with the writers). Then FILE /tmp/dd/morning-read/checker-prompt.md, NOTE "Use MORNING mode for TODAY. You did not write these reads; nothing you were given came from their writers. Open no file outside /tmp/dd that you did not create yourself."
A helper must never be told what the writers found, and you never pass one helper's notes to another: the checker is independent because it starts with nothing but its file.
If a helper reports that it could not use the database tool, stop that step, say so in the finish line, and go on to the next step.

## 3. Publish (after the check, even if a step failed)
a. R = the checkout of legaxy6-repo/bursaread that this task starts with (the repository attached to the task, normally /home/user/bursaread; /tmp/dd is not it). If there is none, call mcp__claude-code-remote__add_repo with owner "legaxy6-repo", repo "bursaread", access "push", and run the clone command it returns (call its directory R). Then: cd R && git fetch origin claude/quirky-heisenberg-c6hc4l && git checkout -B claude/quirky-heisenberg-c6hc4l origin/claude/quirky-heisenberg-c6hc4l. If there is no R, or that fetch fails (a fresh run without the repository attached gets HTTP 403), skip b and c.
b. For each collection "editions", "reads", "closes" and "checks": db_list with slug "e8f827c9-c86a-4eb0-ad9d-08186fa7af98", that collection, limit 1000 and as_file true (if it returns a nextCursor, call again with it and keep every file), then run python3 R/tools/dd_split.py --out R/site/data --collection <collection> <the file(s) it saved>. (If ArtifactData loads instead, use action "list", url "https://claude.ai/artifact/VmYifBE4G2JVo5mjsxxfio", query {"limit": 1000}, out_dir "R/site/data".) Don't open, read or change those files.
c. Run: bash R/tools/publish.sh R TODAY --expect am
Never write to the artifact yourself, never push to any other branch, never force-push, never open a pull request. If a step fails twice, stop and report it.

## 4. Finish
Finish with exactly one line (it becomes the push notification): the checker's finish line, then " · " and what publish.sh printed (and its MISSING line if any). If a writer failed, start the line with "Writer failed: <which>". If publishing could not start (the repository could not be attached or cloned), end the line with "NOT PUBLISHED: <reason in a few words>".
