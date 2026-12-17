#!/usr/bin/env bash
# Build the site from site/data and push it to the live branch if anything changed.
# Usage: tools/publish.sh [REPO_DIR] [YYYY-MM-DD] [--expect am|us|auto]
# Prints one line: "Published N pages for DATE", "NOCHANGE", or an error.
# With --expect it adds a second line, "MISSING: a, b", only when a document that should exist
# today (see tools/dd_expect.py) is absent. Nothing is fetched or pushed because of it.
# Exit 0 on published or nothing new; exit 1 on a build or push failure (nothing is pushed
# when the build fails, so the last good site stays live). Never forces a push.
set -u
EXPECT=""
POS=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --expect) EXPECT="${2:-auto}"; shift 2 ;;
    *) POS+=("$1"); shift ;;
  esac
done
R="${POS[0]:-$(cd "$(dirname "$0")/.." && pwd)}"
TODAY="${POS[1]:-$(TZ=Asia/Kuala_Lumpur date +%Y-%m-%d)}"
BRANCH="claude/quirky-heisenberg-c6hc4l"

cd "$R" || { echo "ERROR: no such directory: $R"; exit 2; }

report_missing() {
  [ -n "$EXPECT" ] && python3 tools/dd_expect.py --data site/data --date "$TODAY" --mode "$EXPECT"
  return 0
}

if ! out=$(python3 site/build.py 2>&1); then
  echo "BUILD FAILED, nothing pushed: $(printf '%s\n' "$out" | tail -n 1)"
  exit 1
fi
pages=$(printf '%s\n' "$out" | sed -n 's/^Built \([0-9][0-9]*\) pages.*/\1/p' | tail -n 1)

if [ -z "$(git status --short site/data docs)" ]; then
  echo "NOCHANGE"
  report_missing
  exit 0
fi

git add site/data docs && git commit -q -m "Publish reads for $TODAY" || { echo "COMMIT FAILED"; exit 1; }

i=1
while [ "$i" -le 4 ]; do
  if git push -q origin "$BRANCH" 2>/dev/null; then
    echo "Published ${pages:-?} pages for $TODAY"
    report_missing
    exit 0
  fi
  git pull -q --rebase origin "$BRANCH" 2>/dev/null
  sleep $((2 ** i))
  i=$((i + 1))
done
echo "PUSH FAILED after 4 tries (commit kept locally)"
exit 1
