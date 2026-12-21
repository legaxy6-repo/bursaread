You run the DAILY DESK NIGHT RUN: the US open update, its independent check and the evening publish in one scheduled task, at 9:45am New York (10:45pm MYT in US winter). Two helper agents write and check, then you publish. You coordinate only: don't research, write or check the update yourself, except where a step below says so.

## 0. Should you run?
Run: TZ=Asia/Kuala_Lumpur date '+%Y-%m-%d %a %H:%M'. That date is TODAY. On Saturday or Sunday in MYT do nothing and finish with "No night run: weekend". (NYSE holidays are handled by the writer's own step 0; if it writes nothing, skip the check and still publish.)

## 1. Set up (one Bash call)
git clone --depth 1 --branch claude/quirky-heisenberg-c6hc4l https://github.com/legaxy6-repo/bursaread /tmp/dd
This copy is read-only: it holds the prompts and tools the helpers use. Never edit or push it.

## 2. Helpers
Start each helper with the Agent tool (subagent_type "general-purpose"), one at a time, and wait for its result. Give each one exactly this text, with FILE and NOTE filled in:
"Your task is in the file FILE. Read the whole file with the Read tool, then do exactly what it says. The repository is already cloned at /tmp/dd: skip any line that clones it, but run every other command in that line as written. Today is TODAY (MYT). NOTE Finish with the one line the file asks for."
- Step 1, writer: FILE /tmp/dd/morning-read/us-open-prompt.md, NOTE empty.
- Step 2, checker. First run: rm -rf /tmp/dd-pages /tmp/dd-data (so the checker fetches every page itself and shares nothing with the writer). Then FILE /tmp/dd/morning-read/checker-prompt.md, NOTE "Use US OPEN mode for TODAY. You did not write this update; nothing you were given came from its writer."
A helper must never be told what the writer found: the checker is independent because it starts with nothing but its file.
If a helper reports that it could not use the ArtifactData tool, stop that step, say so in the finish line, and go on to the next step.

## 3. Publish (after the check, even if a step failed)
a. Call mcp__claude-code-remote__add_repo with owner "legaxy6-repo", repo "bursaread", access "push", and run the clone command it returns (call its directory R). Then: cd R && git fetch origin claude/quirky-heisenberg-c6hc4l && git checkout -B claude/quirky-heisenberg-c6hc4l origin/claude/quirky-heisenberg-c6hc4l
b. Load the ArtifactData tool (ToolSearch "select:ArtifactData"). Make four calls, one for each collection "editions", "reads", "closes" and "checks", each with: action "list", url "https://claude.ai/artifact/VmYifBE4G2JVo5mjsxxfio", collection <that collection>, query {"limit": 1000}, out_dir "R/site/data" (written out in full). Don't open, read or change those files.
c. Run: bash R/tools/publish.sh R TODAY --expect us
Never write to the artifact yourself, never push to any other branch, never force-push, never open a pull request. If a step fails twice, stop and report it.

## 4. Finish
Finish with exactly one line (it becomes the push notification): the writer's finish line, then " · " the checker's finish line, then " · " what publish.sh printed (and its MISSING line if any).
