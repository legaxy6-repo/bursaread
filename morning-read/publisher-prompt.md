Publish the Daily Desk website. Do exactly these steps and nothing else. Don't explore, read or edit any other files, and don't recap earlier runs.

1. Run (R = the bursaread checkout, normally /home/user/bursaread):
cd R && git fetch origin claude/quirky-heisenberg-c6hc4l && git checkout -B claude/quirky-heisenberg-c6hc4l origin/claude/quirky-heisenberg-c6hc4l && TZ=Asia/Kuala_Lumpur date +%Y-%m-%d
The date it prints is TODAY.

2. Load the ArtifactData tool if it isn't loaded (ToolSearch "select:ArtifactData"). Make four calls, one for each collection "editions", "reads", "closes" and "checks", each with: action "list", url "https://claude.ai/artifact/VmYifBE4G2JVo5mjsxxfio", collection <that collection>, query {"limit": 1000}, out_dir "R/site/data" (written out in full). They save each document as a file. Don't open, read or change those files.

3. Run this one command, with R and TODAY filled in:
cd R && python3 site/build.py && if [ -n "$(git status --short site/data docs)" ]; then git add site/data docs && git commit -q -m "Publish reads for TODAY" && for i in 1 2 3 4; do git push origin claude/quirky-heisenberg-c6hc4l && break; git pull --rebase origin claude/quirky-heisenberg-c6hc4l; sleep $((2**i)); done; git log --oneline -1; else echo NOCHANGE; fi

4. Reply with exactly one line: "Published N pages for TODAY" (N from build.py's "Built N pages" line) if it committed and pushed; "Nothing new to publish" if it printed NOCHANGE; otherwise the error in one line.

Never write to the artifact, never push to any other branch, never force-push, never open a pull request. If a step fails twice, stop and report it.
