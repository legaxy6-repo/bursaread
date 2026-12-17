# Daily Desk tools

Two small command-line tools keep raw web pages out of the expensive model's context, and let code do the
rule checks the independent checker used to do by reading. Python standard library only (3.8+).
Scheduled runs clone this repo read-only; keep the tools stdlib-only.

## dd_rules.py
Runs the rule checks on the reads: math, one number one owner, the closes row, source spread, gaps wording,
allowed and banned sources, link and inference labels, calendar weekdays, advice wording, and the ringgit
rates and OPR against BNM's API. It prints one JSON object (flags, candidates for a person to judge,
verified, unverifiable, errors) and exits 0 whenever it ran; exit 2 means a bad argument.

    usage: python3 tools/dd_rules.py --data DIR --date YYYY-MM-DD --mode {am,us} [--no-bnm] [--bnm-timeout SECONDS]

DIR holds editions/, reads/, closes/ and optionally checks/, one <doc_id>.json per document (raw, or wrapped
as {"id", "data"}). `--no-bnm` skips the BNM calls.

## page_text.py
Fetches a page (cached in /tmp/dd-pages) and prints its title, final url, publish date and only the
paragraphs that contain your terms. Exit codes: 0 ok, 3 HTTP status 400 or more, 4 network error or timeout,
5 an HTML page with under 50 words (it needs a browser).

    usage: python3 tools/page_text.py URL [--grep TERM]... [--max-chars N] [--json] [--timeout S] [--no-cache]

For csv, json and plain text it splits on blank lines, or on lines when there are none.

## publish.sh
Builds the site from `site/data` and pushes to the live branch if anything changed. It prints one line:
"Published N pages for DATE", "NOCHANGE", or an error. If the build fails it pushes nothing, so the last good
site stays live. It never forces a push.

    usage: bash tools/publish.sh [REPO_DIR] [YYYY-MM-DD] [--expect am|us|auto]

With `--expect` it adds a second line, `MISSING: a, b`, only when a document that should exist today is
absent (see dd_expect.py). It fetches and pushes nothing extra. On a Malaysian or NYSE holiday the writers
write nothing on purpose, so a MISSING line that day is expected.

## dd_expect.py
Lists the documents that should exist for a date but don't: the edition, its closes row, the six area reads
and the morning check (`am`), or the US Open block and its check (`us`). `auto` picks by Malaysia time.

    usage: python3 tools/dd_expect.py --data DIR --date YYYY-MM-DD --mode {am,us,auto}

## Tests
No network is used.

    python3 -m unittest discover -s tools/tests -v
