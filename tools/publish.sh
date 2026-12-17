#!/usr/bin/env bash
# Build the site from site/data and push it to the live branch if anything changed.
# Usage: tools/publish.sh [REPO_DIR] [YYYY-MM-DD]
# Prints exactly one line: "Published N pages for DATE", "NOCHANGE", or an error.
# Exit 0 on published or nothing new; exit 1 on a build or push failure (nothing is pushed
# when the build fails, so the last good site stays live). Never forces a push.
set -u
R="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
TODAY="${2:-$(TZ=Asia/Kuala_Lumpur date +%Y-%m-%d)}"
BRANCH="claude/quirky-heisenberg-c6hc4l"

cd "$R" || { echo "ERROR: no such directory: $R"; exit 2; }

if ! out=$(python3 site/build.py 2>&1); then
  echo "BUILD FAILED, nothing pushed: $(printf '%s\n' "$out" | tail -n 1)"
  exit 1
fi
pages=$(printf '%s\n' "$out" | sed -n 's/^Built \([0-9][0-9]*\) pages.*/\1/p' | tail -n 1)

if [ -z "$(git status --short site/data docs)" ]; then
  echo "NOCHANGE"
  exit 0
fi

git add site/data docs && git commit -q -m "Publish reads for $TODAY" || { echo "COMMIT FAILED"; exit 1; }

i=1
while [ "$i" -le 4 ]; do
  if git push -q origin "$BRANCH" 2>/dev/null; then
    echo "Published ${pages:-?} pages for $TODAY"
    exit 0
  fi
  git pull -q --rebase origin "$BRANCH" 2>/dev/null
  sleep $((2 ** i))
  i=$((i + 1))
done
echo "PUSH FAILED after 4 tries (commit kept locally)"
exit 1
