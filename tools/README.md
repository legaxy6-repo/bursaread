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
Lists the documents that should exist for a date but don't: the edition, its closes row, the area reads (US, Singapore, Europe, Global)
and the morning check (`am`), or the US Open block and its check (`us`). `auto` picks by Malaysia time.

    usage: python3 tools/dd_expect.py --data DIR --date YYYY-MM-DD --mode {am,us,auto}

## dd_numbers.py
Fetches the fixed-URL numbers the writers used to look up by hand, so they are exact and never left blank.
Groups: `bnm` (USD, SGD, CNY, AUD, EUR, GBP per ringgit, JPY per 100, and the OPR), `ust` (UST 2Y and 10Y,
US Treasury par yield curve), `ecb` (EUR/USD reference rate, USD/SGD worked out from two ECB rates,
deposit facility rate), `bund` (Bund 10Y, the Bundesbank's daily yield), `jgb` (JGB 10Y, Ministry of Finance Japan; not used since
the Japan read ended), `mgs` (MGS 3Y, 5Y and 10Y closing yields, BNM open data, posted about 18:30 the same day), `myor`
(MYOR, BNM open data, posted the next business day). It prints one JSON object: `numbers` (key, label, level, chg or chg_bp, pct, as_of, source,
url, obs_date, prior_date) and `missing` (key, reason). Each group is fetched on its own, so one failing never
stops the others. Exit 0 whenever it ran; exit 2 means a bad argument.

    usage: python3 tools/dd_numbers.py [--asof YYYY-MM-DD] [--groups bnm,ust,ecb,bund,jgb,mgs,myor] [--timeout SECONDS]

`--asof` is the newest date to use (default: today in Malaysia). Each row carries `obs_date`, so a writer can
see which session it describes. BNM publishes the 5pm rates for a date only the next morning (about 09:45),
so before that the newest BNM rate is the day before. SORA, the DAX, the FTSE 100 and the Fed funds rate
have no machine-readable source here and stay with the writers.

## dd_split.py
The artifact database tool (`db_list` or `db_query` with `as_file` true) saves a whole collection as one
text file, one JSON object per line. The site build, dd_rules.py and dd_expect.py need one file per document,
so this writes each line's `data` to DIR/<collection>/<id>.json in exactly the format the old exports used
(unchanged documents give no git change). Unsafe ids are skipped. It never deletes files.

    usage: python3 tools/dd_split.py --out DIR --collection NAME FILE [FILE ...]

## dd_calendar.py
Coming data releases and central-bank events with their official clock times, already in Malaysia time. It reads
four schedules: OpenDOSM (Malaysia), BEA, the US Census Bureau and the Federal Reserve. It prints one JSON object:
`events` (time_myt, region, event, source, url), `usual_times` (the standard time of regular events those schedules
don't hold, such as US CPI or an ECB decision, for when a source gives only the date) and `missing`. One schedule
failing never stops the others. Exit 0 whenever it ran; exit 2 means a bad argument.

    usage: python3 tools/dd_calendar.py [--from YYYY-MM-DD] [--days N] [--timeout SECONDS]

## Tests
No network is used.

    python3 -m unittest discover -s tools/tests -v
