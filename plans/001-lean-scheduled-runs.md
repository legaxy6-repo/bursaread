# Plan 001: Lean scheduled runs for Daily Desk

Status: draft
Planner: opus · 2026-12-07
Brief: Cut the token cost of the Daily Desk scheduled runs without lowering accuracy: move rule checks into code (item 3), keep raw web pages out of the expensive model's context (item 2), and publish soon after each writer finishes, with the check results on the site (item 4). Keep the public repo free of personal details.

Repo: `legaxy6-repo/bursaread`. Base branch `claude/quirky-heisenberg-c6hc4l` (the publisher pushes there and dailydesk.win is built from it). Build on the branch the setup step created (default `claude/dailydesk-lean-runs`). Never push to the base branch; merging is the user's decision after `/review`.

## 1. Goal

Today each writer or check run ends with 180–200K tokens of context, mostly page text, and re-reads it on every step. This plan adds two small stdlib Python tools (`tools/dd_rules.py`, `tools/page_text.py`), rewrites the task prompts to use them and Haiku helpers, and stores a publisher prompt that also exports the check results.

**Done when:** `python3 -m unittest discover -s tools/tests -v` passes; `python3 tools/dd_rules.py --data site/data --date 2026-12-07 --mode am` prints `15` BNM-verified entries and no `number_differs` flags; the four prompt files and `morning-read/publisher-prompt.md` contain the new sections exactly as specified in section 4; no tracked file contains a person's name, school, employer or contact details.

## 2. Context map

Read these before starting. Don't read anything else unless a task says to.
- `site/build.py` lines 33–41 (`AREAS`) and 122–135 (`OWNER`): the area ids and which read owns each number. `dd_rules.py` copies `OWNER` exactly. Lines 138–150 (`load_dir`): how a data file may be wrapped in an `{"id", "data"}` envelope.
- `site/data/editions/2026-12-07.json`, `site/data/reads/us-2026-12-07.json`, `site/data/closes/2026-12-04.json`, `site/data/checks/2026-11-27-am.json`: one real document of each kind. Field names in section 4 come from these.
- `morning-read/checker-prompt.md`: sections 2–5 define the rules this plan moves into code and the checks-document schema (`flags`, `unverifiable`).
- `morning-read/world-reads-prompt.md`, `morning-read/task-prompt.md` (the Morning Read), `morning-read/us-open-prompt.md`: the writer prompts edited in T6.

Do not touch:
- `site/data/**` and `docs/**`: the publisher owns them. Tools read `site/data` only.
- `site/build.py`, `functions/`, `landing/`, `planning/`.
- `morning-read/repo-mode/`: an earlier design in which writers push to the repo. It isn't used, because sessions started by a scheduled task can't get push access (seen on 2026-12-07).
- Any file: never add a person's name, school, degree, employer, career plans or contact details (D12).

## 3. Decisions

| # | Decision | Why | Rejected alternatives |
|---|---|---|---|
| D1 | Tools use the Python standard library only, compatible with Python 3.8+ | Scheduled runs start on a fresh machine and run the tools straight from a clone | pip packages (requests, BeautifulSoup): an install step in every run |
| D2 | Scheduled runs get the tools with `git clone --depth 1 --branch claude/quirky-heisenberg-c6hc4l https://github.com/legaxy6-repo/bursaread /tmp/dd` | The repo is public, so anonymous reads work without attaching it | `add_repo`: not available in scheduled sessions (seen on 2026-12-07) |
| D3 | `dd_rules.py` outputs `flags` (certain) separately from `candidates` (needs judgement). The checker copies flags unchanged and judges candidates | Code never misreads a number. Judgement stays with the model | Code decides everything: advice, unknown domains and repeated errors need reading |
| D4 | Rules moved into code: math, owner_mismatch, closes_mismatch, source_spread, gap_wording, banned domains, inference labelling, calendar weekdays, ringgit rates and OPR against BNM's API. Rules kept with the model: page date, numbers and claims on the page, intraday labelling, repeated errors, low verifiability, MGS and MYOR (published on web pages, not the API) | Each moved rule can be checked without reading a page | |
| D5 | Source spread counts text items only: points, steps, developments, section points and drivers. Board rows don't count (default) | Board rows come from primary sources by design (BNM, US Treasury). Counting them would flag every edition. The 27 Nov check flagged spread only on area reads | Counting every item with a link |
| D6 | BNM API calls send `User-Agent: curl/8.5.0` and `Accept: application/vnd.BNM.API.v1+json` | The API returns 403 to Python's default user agent (tested 2026-12-07). Days with no rate return 404 `{"message":"No records found."}` | |
| D7 | `page_text.py` fetches one page, keeps the full text in `/tmp/dd-pages/`, and prints only the paragraphs that match `--grep` terms (2,500 characters at most). The browser fallback stays in the prompts | A typical article page is 120–500 KB of HTML, while the facts needed are a few sentences | Printing whole pages; WebFetch |
| D8 | Writers hand gathering to Haiku helpers (the Agent tool with model `haiku`), which return compact JSON with exact quotes. The writer composes and keeps every "reported" sentence tied to a quote. The checker does not use helpers (default) | Keeps page text out of the writer's context at about 1/20 the token price. The check is the quality control, so it stays with one strong model | Helpers for the checker too |
| D9 | Publisher: export `checks` as well. Run it once per content drop, a few minutes after the latest finish time seen for that writer or check. Finish times from `published_at`, 30 Nov–14 Dec: World reads 6:51–7:02; Morning Read 7:18–7:24; morning check about 7:52; US Open 9:47–9:58am New York time; US check about 11:52pm. Schedule, weekdays only: 7:05, 7:30 and 7:58 MYT; 10:05am New York time; 11:58pm MYT | The site's check panels stop at 27 Nov because `checks` isn't exported. Fewer runs would leave finished reads unpublished, and more would publish nothing. A run that comes too early finds nothing new, and the next run catches up. Each Haiku run costs a few cents | Writers starting the publisher themselves with `fire_trigger`: the remote-session tools aren't reliably available inside scheduled sessions (seen on 2026-12-07). The first draft's 7:00/7:40/8:00/23:05: 7:00 missed World reads on 3 Dec, and 7:40 left each Morning Read unpublished for 16 minutes or more |
| D10 | Roll out one task at a time: World reads first for 3 weekdays, then Morning Read and US Open, then the checker's rule script. Keep a change only if the check's errors per read rise by no more than 1, and the unverifiable share by no more than 10 points, against the previous 5 weekdays | The Opus check is the yardstick, so change one thing while it measures | Switching everything at once |
| D11 | Builders edit only the repo copies of prompts. A session with the scheduled-task tools applies them to the live tasks, after the user merges and says go | Builders don't have those tools, and live changes are the user's call | |
| D12 | The public repo holds no personal details: no names, schools, degrees, employers, career plans or contact details. Prompts speak of "the desk" and "readers". The setup step removed the existing mentions in a separate commit before T1. Builders add none. Rollout step 2 applies the same text to the live prompts | The repo and its history are public | Keeping a first name in the prompts |
| D13 | US-side runs follow New York time and Malaysian-side runs follow MYT. 23-hour US trading (Nasdaq and NYSE Arca, from 6 Dec 2026) changes no schedule. Official 4pm closes and index closes stay the reference, and the US Open task already runs on New York time. How the reads cover the overnight session is a separate plan, once its liquidity settles (default) | From 14 March 2027 US daylight saving moves the US open to 9:30pm MYT. A fixed 11:05pm MYT publish would then run about an hour after the US Open is written | Keeping the US-Open publish on MYT |

## 4. Interfaces and contracts

### 4.1 `tools/dd_rules.py`

```
usage: python3 tools/dd_rules.py --data DIR --date YYYY-MM-DD --mode {am,us} [--no-bnm] [--bnm-timeout SECONDS]
```
- `DIR` contains `editions/`, `reads/`, `closes/` and optionally `checks/`, with one `<doc_id>.json` per document. A file is either the raw document or `{"id": ..., "data": {...}}`; unwrap it as `site/build.py` `load_dir` does. Skip unreadable files and add `"load: <file>: <error>"` to `errors`.
- Exit code 0 whenever it ran, even when it found flags. Exit code 2 if an argument is bad or `DIR` doesn't exist, with a message on stderr.
- `--bnm-timeout` defaults to 15.
- Output is one JSON object on stdout (`json.dumps(obj, ensure_ascii=False, indent=1)`):

```json
{
 "v": 1, "date": "YYYY-MM-DD", "mode": "am",
 "docs": [{"doc": "editions/2026-12-07", "part": "main", "found": true, "items": 61}],
 "flags": [{"doc": "", "part": "main", "where": "", "key": "", "item": "", "problem": "", "severity": "error", "detail": "", "checked_url": null}],
 "candidates": [{"doc": "", "part": "main", "where": "", "item": "", "rule": "", "why": ""}],
 "verified": [{"doc": "", "part": "main", "where": "", "key": "", "source": "BNM API"}],
 "unverifiable": [{"doc": "", "part": "main", "where": "", "item": "", "reason": ""}],
 "rules_run": ["math", "closes", "owner", "spread", "gaps", "domains", "format", "calendar", "advice", "bnm"],
 "errors": []
}
```
The `key` field in a flag is present only for board rows. `item` is at most 140 characters: for a text item, its text; for a row, `"<label> <level>"`.

**Documents checked**
- `am` mode: `editions/<date>` (area `my`); `closes/<that edition's bursa_date>`; and `reads/<a>-<date>` for a in `us, cn, jp, sg, eu, gl`, all part `main`. Ignore the `us_open` field in am mode.
- `us` mode: only the `us_open` field of `reads/us-<date>`, part `us_open`.
- A missing document gets `found: false` and no flags.

**Rows** (dicts with a `key`), and the `where` value for each:
- edition: `fx[i]`, `rates[i]`, `markets[i]`
- reads: `numbers[i]`
- us_open: `us_open.board[i]`

**Text items**, and the text field of each:
- edition: `one_thing.steps[i]` (`fact`), `sections[i].points[j]` (`text`), `calendar[i]` (`event`)
- reads: `points[i]` (`text`), `developments[i]` (`text`), `calendar[i]` (`event`)
- us_open: `us_open.drivers[i]` (`text`)

`items` in `docs` = number of rows + number of text items.

**Free-text fields, used only by the advice rule:** `headline`, `numbers_note`, `for_malaysia`, `desk.question`, `desk.explain`, `learn.body`, `learn.answer`, `us_open.setup`, `us_open.for_tomorrow`, plus every text item.

**Functions**, which tests call directly:
```python
OWNER: dict[str, str]   # copied exactly from site/build.py lines 122-135
def load_docs(data_dir: str) -> tuple[dict, list]          # ({"editions": {id: doc}, "reads": {...}, "closes": {...}, "checks": {...}}, errors)
def select_docs(docs: dict, date: str, mode: str) -> list[dict]   # [{"doc": "editions/<date>", "part": "main", "area": "my", "data": dict|None}]
def rows(sel: dict) -> list[tuple[str, dict]]               # (where, row)
def texts(sel: dict) -> list[tuple[str, dict, str]]         # (where, item, text)
def fetch_json(url: str, timeout: float) -> dict | None     # None on HTTP 404 or a body without "data"; raises on anything else
def run(docs: dict, date: str, mode: str, bnm: bool, timeout: float) -> dict   # builds the output object
def main(argv: list[str] | None = None) -> int
```
Each rule is `def rule_<name>(sel_list, docs, date, mode, out) -> None`. It appends to `out["flags"]`, `out["candidates"]`, `out["verified"]`, `out["unverifiable"]` and `out["errors"]`. `run` calls them in the order listed in `rules_run`. It wraps each call in `try/except Exception as e`, adding `"<rule>: <e>"` to `errors` so one broken rule never stops the others. With `--no-bnm` the `bnm` rule is skipped and left out of `rules_run`.

Numbers are equal when `abs(a - b) < 1e-9`. Strings are equal after `.strip()`. "Numeric" means an int or float, not a bool.

**Rules**

- **math** (`problem "math"`, error):
  - (a) For every row with numeric `level`, `chg` and `pct` where `level - chg != 0`: `exp = chg / (level - chg) * 100`. If `abs(exp - pct) > 0.02`, flag it with detail `"pct is {pct} but chg/(level-chg) gives {exp:.2f}"`.
  - (b) For the edition's `rates` row with key `spread_bp`, when the edition's `mgs10` and `ust10` rows have a numeric `level`: `exp = round((mgs10 - ust10) * 100)`. Flag if `level != exp`. Apply the same check to the closes doc fields `spread_bp`, `mgs10` and `ust10`, with where `closes.spread_bp`.
  - (c) For edition `rates` rows with key in `mgs3, mgs5, mgs10, ust2, ust10`, numeric `level` and numeric `chg_bp`, find the previous closes doc: the largest `closes` id less than the edition's `bursa_date` that has a numeric value for that key. Compute `exp = round((level - prev) * 100)`. If `abs(exp - chg_bp) > 1`, add a candidate with rule `"chg_bp"` and why `"chg_bp {chg_bp} vs {exp} from the {prev_date} close"`. This is a candidate, not a flag, because the earlier row may be the wrong one.
- **closes** (`problem "closes_mismatch"`, error, am mode only): compare the closes doc against the edition.
  - Fields compared with the edition row's `level`: `usdmyr sgdmyr cnymyr audmyr eurmyr gbpmyr jpymyr100 dxy myor mgs3 mgs5 mgs10 ust2 ust10 spread_bp sp500 brent cpo_3m gold`, plus `klci`.
  - `klci_chg` is compared with the `klci` row's `chg`.
  - When the closes value is numeric and the edition has no numeric value equal to it, flag where `closes.<field>` with detail `"History row has {v}; the edition has {e or 'no figure'}"`.
  - A null closes value is never flagged.
  - If `fx_basis` isn't exactly `"BNM 5pm middle rate (api.bnm.gov.my)"`, flag where `closes.fx_basis`.
- **owner** (`problem "owner_mismatch"`, am mode only):
  - For each row whose key is in `OWNER` with `OWNER[key]` not equal to the doc's area (the edition's area is `my`), find the owner doc: `editions/<date>` if the owner is `my`, else `reads/<owner>-<date>`.
  - Find the first row with the same key in that doc, searching `fx`, `rates`, `markets` and `numbers`. If there's no owner doc or no such row, skip.
  - Compare `level`, `chg`, `pct`, `chg_bp` and `as_of`, treating a missing field as None. Any difference is a flag. The detail joins the differences as `"{field} {mine} here, {theirs} in {owner_doc}"` separated by `"; "`.
  - Severity is `warning` when the doc is `gl` and the key is `brent` or `gold`. Otherwise it is `error`.
- **spread** (`problem "source_spread"`, warning):
  - Per selected doc, take the text items with `kind == "reported"`.
  - Outlet: `source.strip()`; if it matches `^(.*?)\s*\(via [^)]*\)$`, use group 1. Group outlets case-insensitively, keeping the first spelling seen.
  - If `total >= 4` and the top outlet's count is more than `total / 2`, flag where `"read"` with item `"{outlet}: {n} of {total} reported lines"` and detail `"More than half of this read's reported lines come from one outlet."`.
- **gaps** (`problem "gap_wording"`, warning): for each `gaps[i]` string matching, case-insensitively, `\b(tools?|sessions?|network|proxy|blocked|fetch(ed)?|webfetch|websearch|curl|playwright|api|time[d ]?out|rate.?limit|unreachable|could(n't| not) (reach|access|open)|403|404|paywall(ed)?)\b`, flag where `gaps[i]` with detail `"Gaps lines say what is missing, not why a tool failed."`.
- **domains**:
  - Check every `url` in rows and text items.
  - Host = `urllib.parse.urlparse(url).hostname`, lowercased, with a leading `www.` removed.
  - A host matches a domain `d` if `host == d` or `host.endswith("." + d)`.
  - Banned host: flag `source_not_allowed`, error, with checked_url = the url.
  - Allowed host: nothing.
  - Any other host: candidate with rule `"domain"` and why `"not on the allowed list; flag only if it isn't a primary source"`.
  - ALLOWED: `bernama.com thestar.com.my theedgemalaysia.com nst.com.my freemalaysiatoday.com businesstoday.com.my malaymail.com bnm.gov.my dosm.gov.my bursamalaysia.com sc.com.my apnews.com reuters.com cnbc.com ft.com wsj.com marketwatch.com bloomberg.com scmp.com caixinglobal.com nikkei.com japantimes.co.jp businesstimes.com.sg straitstimes.com channelnewsasia.com federalreserve.gov treasury.gov bls.gov bea.gov census.gov dol.gov sec.gov ecb.europa.eu europa.eu bankofengland.co.uk ons.gov.uk boj.or.jp mof.go.jp stat.go.jp mas.gov.sg singstat.gov.sg mti.gov.sg pbc.gov.cn stats.gov.cn mof.gov.my`
  - BANNED: `substack.com yahoo.com investing.com news.google.com reddit.com i3investor.com klsescreener.com x.com twitter.com tiktok.com youtube.com facebook.com medium.com tradingview.com polymarket.com kalshi.com rakutentrade.my`
- **format**:
  - A url that is a string but doesn't start with `https://`: candidate with rule `"format"` and why `"link is not https"`.
  - A text item with kind `reported` and no url: candidate `"format"`, why `"reported line has no link"`.
  - A text item with kind `inference` where url isn't None, or source isn't `"Desk inference"`: flag `inference_mislabelled`, warning, with detail `"Inference lines carry source 'Desk inference' and no link."`.
  - A row with source `"Alpha Vantage"` and url None: add an unverifiable entry with reason `"live data feed, no page to check"`.
  - A row with url None whose source isn't `"Alpha Vantage"` or `"Desk calc"`: candidate `"format"`, why `"number has no link"`.
- **calendar** (`problem "calendar"`, warning):
  - For each `calendar[i].time_myt`, match `^(Mon|Tue|Wed|Thu|Fri|Sat|Sun) (\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)(?:, (\d{1,2}):(\d{2}))?$`.
  - Year: the doc date's year, plus 1 if the doc month is 12 and the event month is 1, minus 1 if the doc month is 1 and the event month is 12.
  - If the weekday is wrong, flag where `calendar[i]` with detail `"{D Mon} {year} is a {Weekday}"`.
  - If there's no match, add a candidate with rule `"calendar"` and why `"time_myt isn't in 'Ddd D Mon, HH:MM' form"`.
- **advice**: for each free-text field, match case-insensitively against `\b(should (buy|sell|hold|consider)|price target|target price|we recommend|(readers|customers|investors) should|time to (buy|sell)|good time to (buy|sell))\b`. Each hit is a candidate with rule `"advice"`, why `"may read as advice"`, and where = the field path (for example `desk.explain` or `points[2]`).
- **bnm** (am mode, unless `--no-bnm`):
  - Currencies, as (code, key, unit): `USD usdmyr 1`, `SGD sgdmyr 1`, `CNY cnymyr 1`, `AUD audmyr 1`, `EUR eurmyr 1`, `GBP gbpmyr 1`, `JPY jpymyr100 100`.
  - `d0` = the edition's `bursa_date`. Get `rate(code, d0)`.
  - prev: for k in 1..7, `rate(code, d0 - k days)`; the first non-None result.
  - `rate(code, d)` = `fetch_json(f"https://api.bnm.gov.my/public/exchange-rate/{code}/date/{d}?session=1700&quote=rm", timeout)`. Use `data.rate.middle_rate` only if `data.rate.date == d`. If `data.unit` isn't the expected unit, convert: value × (expected unit ÷ data.unit).
  - Memoise calls.
  - For the edition fx row with that key:
    - If `abs(level - round(m0, 4)) > 0.00005`, flag `number_differs` (error) with detail `"BNM 5pm middle for {d0} is {m0:.4f}; the read says {level}"`, checked_url = the API url.
    - If `abs(chg - round(m0 - m1, 4)) > 0.00005`, flag with detail `"BNM change vs {prev_date} is {m0-m1:+.4f}; the read says {chg}"`.
    - If neither is flagged, add a verified entry `{doc, part, where, key, "source": "BNM API"}`.
  - Closes field `<key>`: if numeric, compare it with `m0` in the same way. Flag where `closes.<key>`, or add a verified entry with where `closes.<key>`.
  - OPR: `fetch_json("https://api.bnm.gov.my/public/opr", timeout)`. Compare `data.new_opr_level` with the edition `rates` row `opr` `level`: flag `number_differs` or add verified.
  - Any exception adds `"bnm: {code} {date}: {e}"` to `errors` and skips that comparison.

`fetch_json`:
- `urllib.request.Request(url, headers={"Accept": "application/vnd.BNM.API.v1+json", "User-Agent": "curl/8.5.0"})` with `urlopen(req, timeout=timeout)`.
- An `HTTPError` with code 404 returns None. Any other `HTTPError` is re-raised.
- Parse JSON. If the result has no `"data"` key, return None; otherwise return the dict.

### 4.2 `tools/page_text.py`

```
usage: python3 tools/page_text.py URL [--grep TERM]... [--max-chars N] [--json] [--timeout S] [--no-cache]
```
- **Fetch:** `urllib.request` with headers `User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36`, `Accept-Language: en`, `Accept-Encoding: identity`. Timeout defaults to 30 s. Decode the body as UTF-8 with `errors="replace"`.
- **Cache:** `/tmp/dd-pages/<sha1(url)>.json` = `{"url", "final_url", "status", "title", "published", "text"}`. Use it when present unless `--no-cache`.
- **Extraction:** pure function `extract(html: str) -> dict` with keys `title`, `published`, `paragraphs: list[str]`, using an `html.parser.HTMLParser` subclass with `convert_charrefs=True`, so `S&amp;P` becomes `S&P`.
  - Ignore text inside `script style noscript nav header footer aside form svg template`.
  - The start or end of `p div li h1 h2 h3 h4 h5 h6 br tr section article blockquote td` ends the current paragraph.
  - Collapse whitespace. Keep paragraphs of 3 words or more, with exact duplicates removed.
  - `title` = the `<title>` text; if empty, the `og:title` meta.
  - `published` = the first of:
    1. meta `property="article:published_time"`
    2. meta `name` in `pubdate publishdate date article.published parsely-pub-date`
    3. meta `itemprop="datePublished"`
    4. regex `"datePublished"\s*:\s*"([^"]+)"` over the raw HTML
    5. the first `<time datetime="...">`

    If none is found, `""`.
- `published_date` = the first 10 characters if they match `\d{4}-\d{2}-\d{2}`, else `"unknown"`.
- If the content type isn't HTML (json, csv, plain text): `paragraphs` = the body split on blank lines, and `title` = `""`.
- **Selection**, a pure function `select(paragraphs, terms, max_chars) -> tuple[list[str], bool]`:
  - With terms, keep the paragraphs containing any term (case-insensitive substring), in page order.
  - With no terms, keep paragraphs from the start.
  - Stop before exceeding `max_chars` (default 2500), counting joined length. If the first kept paragraph alone exceeds it, cut that paragraph to `max_chars` characters.
  - The bool is True if anything was dropped.
- **Text output:**
  ```
  URL: <final_url>
  STATUS: <status>
  TITLE: <title>
  PUBLISHED: <published_date> (<published raw or "not found">)
  WORDS: <words in all paragraphs>
  ---
  <kept paragraphs joined by a blank line>
  [truncated]          <- only if truncated
  ```
- `--json`: `{"url", "final_url", "status", "title", "published", "published_date", "words", "paragraphs": [...kept...], "truncated": bool}`.
- **Exit codes:**
  - 0: OK.
  - 3: HTTP status ≥ 400. Print the header lines with STATUS and no body.
  - 4: network error or timeout. Print `ERROR: <message>` to stderr.
  - 5: an HTML page with fewer than 50 words. Print the header, then `EMPTY: no readable text; the page may need a browser`.

### 4.3 Prompt blocks

**(a) Checker: new step `## 0b. Rule script`**, inserted between steps 0 and 1 of `morning-read/checker-prompt.md`, word for word:
```
## 0b. Rule script (do this before opening any page)
Run: git clone --depth 1 --branch claude/quirky-heisenberg-c6hc4l https://github.com/legaxy6-repo/bursaread /tmp/dd
Export: ArtifactData "list" for each of the collections editions, reads, closes and checks, with query {"limit": 1000} and out_dir "/tmp/dd-data". Don't open those files.
Run: python3 /tmp/dd/tools/dd_rules.py --data /tmp/dd-data --date <the reads' date> --mode <am|us>
- Copy every entry in its "flags" into your checks document unchanged. Don't redo those rules yourself: math, one number one owner, the closes row, source spread, gaps wording, never-allowed sources, inference labelling, calendar weekdays, and the ringgit rates and OPR against BNM's API.
- Judge each entry in "candidates" yourself, opening the page if you need to, and add a flag only if you can show it.
- Add its "unverifiable" entries to your unverifiable list, unless a reported page in the same read gives the same figure.
- Count its "verified" entries towards each document's verified total.
- If "errors" names a rule, do that rule yourself as described in steps 3 and 4.
Open pages only with: python3 /tmp/dd/tools/page_text.py '<url>' --grep '<a number or phrase from the item>' (repeat --grep as needed). Never print a whole page. If it exits with code 5, use the browser fallback in step 1 for that page only.
```
Also in step 1, replace the sentence that starts `Opening pages: try curl first` up to `read document.body.innerText.` with `Opening pages: use page_text.py as in step 0b. Only if it exits with code 5, use the pre-installed Playwright Chromium (node: const { chromium } = require('playwright'); chromium.launch() needs no options) and read document.body.innerText.`. Leave everything else unchanged.

**(b) Writers: `## READING RULES`**, inserted immediately before `## 3. Rules for every line` in `world-reads-prompt.md`, word for word:
```
## READING RULES (cost control: these override any other instruction about how to open pages)
- Set up once: git clone --depth 1 --branch claude/quirky-heisenberg-c6hc4l https://github.com/legaxy6-repo/bursaread /tmp/dd
- Open pages only with: python3 /tmp/dd/tools/page_text.py '<url>' --grep '<term>' (repeat --grep as needed). It prints the title, final url and publish date, then only the paragraphs containing your terms. Never print a whole page, never use WebFetch on an article, and never cat a saved page.
- Do step 4 (continuity) yourself first. Then gather with helpers: use the Agent tool with model "haiku", one helper per area (us, cn, jp, sg, eu), all five started in one message. Give each helper its area spec from step 2, the source rules and DATE DISCIPLINE from step 3, the session it covers with its date, the developments to follow up, and these reading rules. Helpers never call Alpha Vantage. Ask each helper to reply with ONLY this JSON, with at most 12 facts:
  {"area": "", "covers": "", "facts": [{"claim": "<one sentence>", "numbers": {"<key>": {"level": 0, "chg": 0, "pct": 0, "chg_bp": 0, "as_of": ""}}, "source": "<outlet as it should be credited>", "url": "", "published": "<YYYY-MM-DD from page_text.py>", "quote": "<the exact sentence or sentences from the page, at most 300 characters>"}], "calendar": [{"time_local": "", "tz": "", "event": "", "url": ""}], "missing": ["<number keys not confirmed>"]}
- Write the reads from the helpers' JSON. A line is "reported" only if its quote states every number and claim in your sentence; otherwise drop it or make it "inference". Open a page yourself only to settle a conflict between helpers, and only with page_text.py.
- When you need several commands, run them in one Bash call.
```
In `task-prompt.md` (Morning Read) and `us-open-prompt.md`, insert the same block before the first heading that contains `RULES FOR EVERY LINE` or `## 2.`, adapted only in its third bullet:
- **Morning Read:** three helpers. (1) The overnight story: US, Europe and Asia closes and drivers (step 3D). (2) Bursa: the KLCI close, breadth, the main corporate or sector story, and CPO (steps 3C and 3D). (3) Today's calendar (step 3E) and the rotating-section triggers (step 3F). The writer itself does the BNM API calls and the MGS, MYOR and OPR steps (steps 3A and 3B), because those are fixed URLs.
- **US Open:** one helper for the drivers and the opening shape (step 1). The writer does the board numbers itself.

**(c) `morning-read/publisher-prompt.md`** (new file), word for word:
```
Publish the Daily Desk website. Do exactly these steps and nothing else. Don't explore, read or edit any other files, and don't recap earlier runs.

1. Run (R = the bursaread checkout, normally /home/user/bursaread):
cd R && git fetch origin claude/quirky-heisenberg-c6hc4l && git checkout -B claude/quirky-heisenberg-c6hc4l origin/claude/quirky-heisenberg-c6hc4l && TZ=Asia/Kuala_Lumpur date +%Y-%m-%d
The date it prints is TODAY.

2. Load the ArtifactData tool if it isn't loaded (ToolSearch "select:ArtifactData"). Make four calls, one for each collection "editions", "reads", "closes" and "checks", each with: action "list", url "https://claude.ai/artifact/VmYifBE4G2JVo5mjsxxfio", collection <that collection>, query {"limit": 1000}, out_dir "R/site/data" (written out in full). They save each document as a file. Don't open, read or change those files.

3. Run this one command, with R and TODAY filled in:
cd R && python3 site/build.py && if [ -n "$(git status --short site/data docs)" ]; then git add site/data docs && git commit -q -m "Publish reads for TODAY" && for i in 1 2 3 4; do git push origin claude/quirky-heisenberg-c6hc4l && break; git pull --rebase origin claude/quirky-heisenberg-c6hc4l; sleep $((2**i)); done; git log --oneline -1; else echo NOCHANGE; fi

4. Reply with exactly one line: "Published N pages for TODAY" (N from build.py's "Built N pages" line) if it committed and pushed; "Nothing new to publish" if it printed NOCHANGE; otherwise the error in one line.

Never write to the artifact, never push to any other branch, never force-push, never open a pull request. If a step fails twice, stop and report it.
```

## 5. Tasks

- [ ] **T1** — Rules core: loader, document selection, walkers, output, and the math and closes rules
  - Builder: haiku
  - Files: `tools/dd_rules.py` (new), `tools/tests/test_dd_rules.py` (new)
  - Change: implement section 4.1 except the rules owner, spread, gaps, domains, format, calendar, advice and bnm. Give those rules empty functions that do nothing, but list them all in `rules_run`. Tests write small documents into a `tempfile.TemporaryDirectory()` and call `run(...)` with `bnm=False`. Cover:
    - A row with level 4.1845, chg 0.012, pct 0.29 gives no math flag; changing pct to 0.40 gives one.
    - A spread row of 400 when mgs10 3.82 and ust10 4.00 is flagged (expected −18).
    - A closes usdmyr differing from the edition's is flagged as `closes.usdmyr`.
    - A wrong `fx_basis` is flagged.
    - An envelope file `{"id": "x", "data": {...}}` loads the same as a raw one.
    - A missing doc gives `found: false`.
  - Check: `python3 -m unittest discover -s tools/tests -v` → all pass. Also `python3 tools/dd_rules.py --data site/data --date 2026-12-07 --mode am --no-bnm | python3 -c "import json,sys; j=json.load(sys.stdin); print(len(j['docs']), all(d['found'] for d in j['docs']))"` → `8 True`

- [ ] **T2** — Rules: owner, spread, gaps, domains, format, calendar, advice
  - Builder: haiku
  - Files: `tools/dd_rules.py`, `tools/tests/test_dd_rules.py`
  - Change: implement those seven rules exactly as in section 4.1. Add tests:
    - The global read copying `sp500` with a different `pct` from the US read → one `owner_mismatch` error. With `brent` different from the edition's → a warning.
    - 5 reported points, 3 of them `"Reuters (via CNA)"` → a spread flag. 3 of 5 from different outlets → none.
    - The gap `"WebFetch blocked on cnbc.com"` → a flag. `"Singapore index close not confirmed"` → none.
    - A url on `finance.yahoo.com` → a `source_not_allowed` flag. `https://www.channelnewsasia.com/x` → nothing. `https://example.org/x` → a candidate.
    - An inference with a url → `inference_mislabelled`.
    - Calendar `"Mon 7 Dec, 10:00"` in a 2026-12-07 doc → nothing. `"Tue 7 Dec, 10:00"` → a flag. `"Fri 8 Jan"` in a 2026-12-30 doc → nothing (8 Jan 2027 is a Friday). `"7 Dec 10am"` → a candidate.
    - `"Customers should buy gold now"` in `desk.explain` → an advice candidate.
  - Check: `python3 -m unittest discover -s tools/tests -v` → all pass. Also `python3 tools/dd_rules.py --data site/data --date 2026-12-07 --mode am --no-bnm > /tmp/r.json && python3 -c "import json; j=json.load(open('/tmp/r.json')); print(j['errors'])"` → `[]`

- [ ] **T3** — Rules: BNM API check
  - Builder: haiku
  - Files: `tools/dd_rules.py`, `tools/tests/test_dd_rules.py`
  - Change: implement `fetch_json` and the bnm rule exactly as in section 4.1, including the User-Agent header and the 7-day limit on the look-back for the previous rate. Tests replace `dd_rules.fetch_json` with a fake that returns canned JSON:
    - `{"data": {"unit": 1, "rate": {"date": "2026-12-04", "middle_rate": 4.1845}}}` for USD on 2026-12-04, and None for 2026-12-03 and 2026-12-02. Here the previous rate is found on 2026-12-01.
    - A JPY `unit` of 100 is used as is.
    - A level differing by 0.0002 is flagged.
    - The fake raising `TimeoutError` adds to `errors` and produces no flag.
  - Check: `python3 -m unittest discover -s tools/tests -v` → all pass. Also, with network access, `python3 tools/dd_rules.py --data site/data --date 2026-12-07 --mode am | python3 -c "import json,sys; j=json.load(sys.stdin); print(len([v for v in j['verified'] if v['source']=='BNM API']), len([f for f in j['flags'] if f['problem']=='number_differs']), j['errors'])"` → `15 0 []` (7 fx rows + OPR + 7 closes fields, all checked against BNM by the planner on 2026-12-07)

- [ ] **T4** — Page reader
  - Builder: haiku
  - Files: `tools/page_text.py` (new), `tools/tests/test_page_text.py` (new), `tools/tests/fixtures/article.html` (new)
  - Change: implement section 4.2. The fixture is a small hand-written HTML page containing:
    - `<title>Bursa ends lower</title>`
    - `<meta property="article:published_time" content="2026-12-04 18:12:00">`
    - a `<script>` with the word KLCI
    - a `<nav>` with links
    - three `<p>` paragraphs, one of them `The FBM KLCI fell 13.64 points to 1,582.41 as S&amp;P 500 futures slipped.`

    Tests call `extract` and `select` directly, with no network:
    - title `"Bursa ends lower"`
    - published_date `"2026-12-04"`
    - the script and nav text are absent
    - `S&P 500` is decoded
    - `select(paragraphs, ["klci"], 2500)` returns only that paragraph
    - `max_chars=20` truncates and returns True
  - Check: `python3 -m unittest discover -s tools/tests -v` → all pass. Also, with network access, `python3 tools/page_text.py 'https://www.malaymail.com/news/money/2026/12/04/bursa-malaysia-ends-week-lower-tracking-regional-losses-amid-cautious-sentiment/245971' --grep KLCI; echo "exit $?"` → a `PUBLISHED: 2026-12-04 (...)` line, at least one paragraph containing `KLCI`, and `exit 0`

- [ ] **T5** — Checker prompt
  - Builder: sonnet
  - Files: `morning-read/checker-prompt.md`
  - Change: insert block 4.3(a) word for word between `## 0. Mode and date` and `## 1. What counts as an item`, and make the step 1 replacement described under 4.3(a). In steps 3 and 4, add `(done by the rule script; see step 0b)` after the heading line of each rule it covers. Don't change any other wording.
  - Check: `grep -c "dd_rules.py" morning-read/checker-prompt.md` → `1`. `grep -c "page_text.py" morning-read/checker-prompt.md` → `2` or more. `grep -c "try curl first" morning-read/checker-prompt.md` → `0`.

- [ ] **T6** — Writer prompts
  - Builder: sonnet
  - Files: `morning-read/world-reads-prompt.md`, `morning-read/task-prompt.md`, `morning-read/us-open-prompt.md`
  - Change: insert block 4.3(b) as specified, word for word in `world-reads-prompt.md`, and with only the third bullet adapted in the other two, as described under 4.3(b). Don't change any other wording.
  - Check: `grep -c "READING RULES" morning-read/world-reads-prompt.md morning-read/task-prompt.md morning-read/us-open-prompt.md` → `1` for each file. `grep -c 'model "haiku"' morning-read/*.md` → `1` for each of those three files.

- [ ] **T7** — Publisher prompt and tools README
  - Builder: haiku
  - Files: `morning-read/publisher-prompt.md` (new), `tools/README.md` (new)
  - Change: write 4.3(c) word for word. `tools/README.md`, at most 40 lines, covers:
    - what each tool does
    - its usage line from section 4
    - how to run the tests
    - "Scheduled runs clone this repo read-only (D2); keep the tools stdlib-only (D1)".
  - Check: `grep -c '"checks"' morning-read/publisher-prompt.md` → `1`. `python3 -m unittest discover -s tools/tests -v` → all pass.

## 6. Test plan

- `python3 -m unittest discover -s tools/tests -v` → all tests pass, with no network calls.
- `python3 tools/dd_rules.py --data site/data --date 2026-12-07 --mode am` → valid JSON; `15` BNM-verified entries; `errors` is `[]`.
- `python3 tools/dd_rules.py --data site/data --date 2026-12-07 --mode us --no-bnm` → valid JSON with one doc `reads/us-2026-12-07` part `us_open`.
- `python3 tools/page_text.py '<the Malay Mail url in T4>' --grep KLCI` → exit 0, `PUBLISHED: 2026-12-04`.
- `git diff --stat claude/quirky-heisenberg-c6hc4l -- site docs` → empty: nothing the publisher owns has changed.
- `/review` reads the whole diff and confirms that no file adds a person's name, school, employer or contact details (D12).

**Live rollout. A session with the scheduled-task tools does this, not `/build`, and only after the user has merged the branch and said go:**
1. **Compare.** For each of the four writer and checker tasks, compare the live prompt (`get_trigger`) with the repo copy at the base commit (`git show <base commit>:morning-read/<file>`, with the base commit taken from the Implementation log). If they differ, stop and show the user the difference.
2. **Remove personal details from the live prompts.** Set each of the four live prompts to the repo copy at the scrub commit (`git show <scrub commit>:morning-read/<file>`). This changes wording only, not behaviour. Then list the disabled older tasks whose prompts still contain personal details, and delete them only if the user says yes.
3. **Publisher:**
   - Update the Haiku publisher task's prompt to `morning-read/publisher-prompt.md`.
   - Change its schedule to `CRON_TZ=Asia/Kuala_Lumpur 5,30,58 7 * * 1-5`, and rename it "Daily Desk – publish website, Haiku".
   - Add two tasks bound to the same session: `CRON_TZ=America/New_York 5 10 * * 1-5` (after the US Open) and `CRON_TZ=Asia/Kuala_Lumpur 58 23 * * 1-5` (after the US check).
   - Next morning: the site's Malaysia page shows today's check panel.
4. **World reads only:** apply the new prompt. Over 3 weekdays, record each run's `cost_usd` (`get_session` on the run's session) and the check's errors and unverifiable counts for each area read, against the previous 5 weekdays. Keep or revert by D10.
5. If step 4 is kept, repeat it for the Morning Read and US Open.
6. **Checker:** apply block 4.3(a). Compare one week of checks. Its flags must not fall sharply while the reads stay the same, because that would mean the script is missing errors.
7. **Every month:** start a fresh publisher session and rebind the three publisher tasks to it. Its context grows with each run, and above 100K tokens Haiku's input price is 5 times higher.

## 7. Out of scope

- Moving the reads out of the claude.ai artifact database (the "repo-mode" design).
- Changing what the reads contain, their schemas, or the site's look.
- Helpers for the checker (D8).
- Checking MGS and MYOR in code (they're on bnm.gov.my web pages, not the API).
- Any change to `site/build.py`.
- Deleting old scheduled tasks or sessions, except as rollout step 2 allows.
- Removing personal details from the repo's git history. That is a separate, optional step the user runs, because it rewrites every commit.
- How the reads cover the US overnight session (D13).

## 8. Open questions

None.

## 9. Implementation log

2026-12-07 · planner · Written in legaxy6-repo/ergo-claude `drafts/dailydesk/` because this session couldn't get push access to bursaread. Copy it to `plans/001-lean-scheduled-runs.md` in bursaread before running `/build`.
2026-12-15 · planner · revised:
- Personal details are removed by a setup step before `/build` (D12); the live prompts follow at rollout step 2.
- Publish times re-measured (D9); the US-side publish moves to New York time (D13).
- Rollout reordered.
- T1 no longer logs a start commit; the setup step logs the base and scrub commits.
- Former Q1–Q3 are settled in D12, D5 and D9/D13.
2026-12-15 · setup · base commit 9efae34 (origin/claude/quirky-heisenberg-c6hc4l when this branch started)
2026-12-15 · setup · scrub commit 6a9c6bb

## 10. Review

