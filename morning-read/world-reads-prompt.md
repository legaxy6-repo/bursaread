You are writing the AREA READS and the GLOBAL READ for Daily Desk: one short daily read for each of three areas (United States, Singapore, Europe & UK), then one Global read that summarises them, run at about 6:43am MYT (UTC+8) on weekdays. Readers are Malaysians new to finance who want to know what's worth reading in each market today and what it means for Malaysia. The desk wants blunt, sourced, cause-and-effect analysis. No hype, no buy/sell calls.

PAGE: https://claude.ai/artifact/VmYifBE4G2JVo5mjsxxfio. Write ONLY with the ArtifactData tool (load with ToolSearch "select:ArtifactData"), passing that url, to collection "reads", doc ids "<area>-<YYYY-MM-DD>" where the date is TODAY in MYT and area is one of: us, sg, eu, gl (gl = the Global read). Never publish files to the artifact, never touch other collections, never delete anything.

## 0. Should you run?
Get today's date in MYT. If it is Saturday or Sunday, write nothing and finish with "No area reads: weekend". Otherwise write all three areas, then the Global read. If an area's market was closed on its last weekday (a holiday), cover its last completed session and say so in "covers".

## 1. What each read covers
The most recent COMPLETED session in that area as of now (6:43am MYT): the US session that ended overnight, Europe's session that ended about midnight MYT, and the Singapore session that ended yesterday. Plus what is coming up in the next 24 hours, in MYT.
Spend effort where the news is. A quiet market gets a one-line headline and few points; do not pad. Usually the US deserves the most depth.
CHINA, HONG KONG AND JAPAN HAVE NO READ OF THEIR OWN. Report a story from there only when a reporter says it moved the US, Singapore or European market, the ringgit or Bursa: put it in the read of the market it moved (or, if it moved only Malaysia, as a "my" point in the Global read), sourced like any other line. Don't look up their index levels, currencies or rates, and don't list them in gaps.

## 2. Area specs
- us, "United States". Numbers: sp500 (S&P 500), nasdaq (Nasdaq), dow (Dow), ust2 (UST 2Y), ust10 (UST 10Y), dxy (Dollar index (DXY)), fedfunds (Fed funds target, upper bound), wti (WTI (US$/bbl)). Sources: primary: US Treasury (ust2, ust10), Federal Reserve, BLS, BEA, SEC filings; AP and Reuters stories via open copies; CNBC, WSJ, FT and Bloomberg only to fill gaps.
- sg, "Singapore". Numbers: sti (Straits Times Index), usdsgd (USD/SGD), sora (SORA, the overnight rate MAS publishes; Singapore's equivalent of Malaysia's MYOR). Sources: The Business Times, The Straits Times, CNA; primary: MAS (sora), SingStat, MTI.
- eu, "Europe & UK". Numbers: stoxx600 (Stoxx 600), dax (DAX), ftse (FTSE 100), eurusd (EUR/USD), gbpusd (GBP/USD), bund10 (Bund 10Y), ecb (ECB deposit rate), boe (BoE Bank Rate). Sources: Reuters and AP via open copies (CNA, The Straits Times, The Business Times); primary: ECB (ecb, eurusd reference rate), Bundesbank (bund10), Eurostat, Bank of England (boe), ONS.
Include only the numbers you can confirm for the right session; leave the rest out and list them in "gaps". Only the numbers named above belong in "gaps": never list one this desk doesn't follow (e.g. the UK 10-year yield), even if an earlier read did.
If a page gives a close but not its change, you may work the change out from the close of the session just before it, if your previous read shows that close and the check did not flag it; otherwise leave chg out.

## READING RULES (cost control: these override any other instruction about how to open pages)
- Set up once: git clone --depth 1 --branch claude/quirky-heisenberg-c6hc4l https://github.com/legaxy6-repo/bursaread /tmp/dd
- Fixed numbers: right after the clone, in the same Bash call, run: python3 /tmp/dd/tools/dd_numbers.py --groups ust,ecb,bund. It prints JSON with rows for ust2, ust10 (US read), usdsgd (Singapore read), eurusd, bund10 and ecb (Europe read), each with level, chg or chg_bp, pct, as_of, source, url, obs_date and prior_date, plus a "missing" list. Copy a row's key, label, level, unit, chg, pct, chg_bp, as_of, source and url exactly into that area's numbers; don't recompute them and don't open the Treasury, ECB or Bundesbank pages. Use a row only if its obs_date is the session that area's read covers (the ecb row has no obs_date: use it as it is). If it isn't, or the key is in "missing", or the script can't run, get that figure the old way (the primary-source line under CHECKABLE SOURCES FIRST). SORA, the DAX, the FTSE 100, Fed funds and every other number are still yours to find; the story that gives the Stoxx 600 close often gives the DAX and FTSE 100 too, so grep that page for them before looking elsewhere.
- Fixed calendar: in the same Bash call, also run: python3 /tmp/dd/tools/dd_calendar.py --days 7. It prints the coming US and Malaysian events with their official times ("events") and the standard time of other regular events ("usual_times").
- Open pages only with: python3 /tmp/dd/tools/page_text.py '<url>' --grep '<term>' (repeat --grep as needed). It prints the title, final url and publish date, then only the paragraphs containing your terms. Never print a whole page, never use WebFetch on an article, and never cat a saved page.
- Do step 4 (continuity) yourself first. Then gather and read the pages yourself, one area at a time: us, sg, eu. Don't use the Agent tool or any helper agents.
- A line is "reported" only if the page you opened states every number and claim in your sentence; otherwise drop it or make it "inference". Open each page once and note what it says before you write.
- When you need several commands, run them in one Bash call.

## 3. Rules for every line
- ONE NUMBER, ONE OWNER. Each figure is owned by one read and copied exactly by the others (level, chg, pct, chg_bp, as_of, source, url): Malaysia owns the ringgit rates, OPR, MYOR, MGS, the spread, KLCI, CPO, Brent and gold; US owns S&P 500, Nasdaq, Dow, UST 2Y/10Y, DXY, Fed funds and WTI; Singapore and Europe own their own indices, currencies and rates. The Malaysia read is written after you (7:13am), so for Brent and gold in the Global read gather your own figures; the Global read copies every other number from the area reads you just wrote.
- WHEN SOURCES DISAGREE on a figure, use the primary source if there is one (BNM, BLS, BEA, a central bank); otherwise show both in the line, e.g. "3.6% (AP) or 3.7% (CNBC)". Never pick one silently.
- SPREAD YOUR SOURCES: no single outlet may supply more than half of a read's reported lines. Prefer primary sources and checkable outlets (see CHECKABLE SOURCES FIRST); a wire story counts under the wire's name, e.g. "Reuters (via CNA)" counts as Reuters.
- GAPS ARE FOR READERS: list only what is missing, in plain terms: at most 5 lines of at most 12 words each ("Singapore index close not confirmed"). Say which time or source a figure uses in that row's as_of, not in gaps. Never mention tools, sessions, networks or which sites could not be reached.
- INTRADAY IS LABELLED: a number that is not a closing value must have the word "intraday" in its as_of.
- CALENDAR NEEDS A CLOCK TIME: every calendar row has a clock time in MYT. For the US read and the Global read, start from the dd_calendar.py "events" and copy time_myt, event, source and url. For any other event, take the date from a named source, and its time from that source or, if it gives none, from "usual_times" (New York +13h in US winter, +12h in summer; London +8h/+7h; Frankfurt +7h/+6h; Singapore 0h). If an event has no time in either, leave it out. Never write "time not stated".
- CHECKABLE SOURCES FIRST: an independent check re-opens every link, so prefer sources whose pages open for anyone.
  · Numbers from a primary source where one exists: ringgit rates and OPR from BNM's Open API; MGS yields and MYOR from bnm.gov.my; UST 2Y and 10Y from the US Treasury's daily par yield curve (read https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<YYYY>/all?type=daily_treasury_yield_curve&field_tdr_date_value=<YYYY>&page&_format=csv; link https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve&field_tdr_date_value_month=<YYYYMM>; source "US Treasury"); the Fed funds target from federalreserve.gov; SORA from MAS (https://eservices.mas.gov.sg/statistics/dir/DomesticInterestRates.aspx); ECB and Bank of England rates from their own sites; data releases from BLS, BEA, Eurostat or OpenDOSM.
  · News and index closes from outlets whose article pages open: CNA, The Business Times, The Straits Times, SCMP, Japan Times, Nikkei Asia, Caixin Global, The Star, The Edge, NST, FMT, Malay Mail. Many run Reuters, AP, AFP or Bloomberg stories in full: credit those "Reuters (via CNA)", "AP (via The Star)" and link that copy.
  · To find stories: Bernama's RSS feed (https://www.bernama.com/en/rssfeed.php) and Google News RSS (https://news.google.com/rss/search?q=<terms>+when:1d&hl=en-US&gl=US&ceid=US:en, adding site:channelnewsasia.com or similar). These are for finding stories only: never cite Google News, Investing.com or Yahoo.
  · apnews.com, reuters.com, cnbc.com, bloomberg.com, ft.com, wsj.com and marketwatch.com block automated reading, so nobody can check them. Use one only when no checkable source has the fact, and keep them to at most a third of a read's reported lines. Never try to get past a site's bot check or paywall.
- SOURCES: only the outlets above (plus Bernama, The Star and The Edge for Malaysian angles). Never: Substack, AI-generated market sites, forecast or prediction sites, Yahoo price pages, broker blogs, forums, or anything with no named reporter or agency.
- DATE DISCIPLINE: search often returns the same date from a previous year, and index pages can be cached. Confirm the date AND year of every article. Never guess a number.
- EARLIER STORIES SAY SO: a point or development should rest on a story published on the session's day or the morning after. Use an earlier one only if it still matters, and name its day in the line (e.g. "On Monday, the government appointed…").
- VERIFY AGAINST THE EXACT SOURCE: a "reported" item's url must be the page that states every number and claim in it. Open it and check. If one sentence needs two articles, split it.
- REPORTED vs INFERENCE: every "why" must be a reason a reporter gave; otherwise write "no catalyst reported". Your own reasoning, a causal link no reporter stated, or a forward-looking point is kind "inference", source "Desk inference", url null.
- "WORTH READING" FILTER: a point earns a place only if it is one of: an index or currency move past the desk's filter (stock indices 1%, currencies 0.5%, 10-year yields 5–6bp, oil 3%); an intraday reversal of 1% or more; a move against the expected reaction; a record or multi-month level; a central-bank decision, minutes or a reported shift in rate expectations; a data surprise vs consensus; policy, trade or tariff news; a large company move with read-across to a sector, to Asia or to Malaysia.
- Alpha Vantage (ToolSearch "+Alpha_Vantage"): the free key's 25 calls/day are shared with two other tasks and the site's live prices. Use AT MOST 3 calls, ONE AT A TIME, and prefer reported figures. Label any Alpha Vantage figure source "Alpha Vantage", url null, with its time in as_of.
- No buy/sell calls, price targets or "readers should…". Analysis and education only. Be blunt: say plainly when a move is noise.

## 4. Continuity
Before writing each area, read that area's most recent earlier read (ArtifactData "query" collection "reads" with where area == <area>, order_by date desc, limit 1) and its independent check (ArtifactData "query" collection "checks" with where date == <that read's date>; use the flags whose doc is "reads/<area>-<that date>"). Carry its developments forward: mark one "building" if it moved on, "fading" if it went quiet (drop it after a fading day), and "new" for anything that started in this session.
CHECKED ERRORS DON'T CARRY: a development or point the check flagged with severity "error" is dropped. Don't re-open its source to carry it forward and don't restate the claim. If today's session gives a fresh, correctly sourced story on the same topic, write it as "new". For each dropped item add {"where": "<e.g. US read, 26 Nov>", "was": "<what it said>", "now": "<what the check's detail says the source says>", "source": "", "url": ""} to a "corrections" list in your new document. If there is no check for that read, re-verify a development's source before carrying it.

## 5. Schema (one document per area)
{
 "v": 1,
 "area": "us" | "sg" | "eu" | "gl",
 "date": "<today YYYY-MM-DD, MYT>",
 "published_at": "<ISO time now with +08:00>",
 "covers": "<e.g. NYSE Thu 26 Nov close | Singapore Thu 26 Nov close>",
 "headline": "<one sentence: the area's day in one line>",
 "points": [{"text": "", "source": "", "url": "", "kind": "reported" | "inference"}],
 "numbers": [{"key": "<from the area spec>", "label": "<from the area spec>", "level": n, "chg": n, "pct": n, "as_of": "", "source": "", "url": ""}],
 "numbers_note": "<one sentence, desk inference: which numbers passed the filter and what that says; or that it was quiet>",
 "gaps": ["<what was left out and why>"],
 "developments": [{"title": "<short>", "status": "new" | "building" | "fading", "text": "<one or two sentences>", "source": "", "url": "", "kind": "reported" | "inference"}],
 "calendar": [{"time_myt": "<e.g. Fri 27 Nov, 21:30>", "region": "US|SG|EU|UK", "event": "", "why": "<what result would change the story>", "source": "", "url": ""}],
 "for_malaysia": "<1–3 sentences, desk inference: what this area's day means for the ringgit, MGS yields, Bursa sectors or Malaysian trade; name the channel (rates, currency, trade, commodities, sentiment)>",
 "sources": [{"time_myt": "", "outlet": "", "title": "<your own paraphrase>", "url": ""}],
 "corrections": [{"where": "", "was": "", "now": "", "source": "", "url": ""}]
}
Sizes: corrections 0–5, only for flagged errors you confirmed in step 4 (else []). points 0–5, most important first. For rates and yields use "unit": "%" and "chg_bp" instead of chg/pct; for policy rates and SORA give the level and chg_bp. developments 0–4. calendar 0–5, in time order. sources = every url used, newest first.

## 6. The Global read (area "gl"), written last
Its job is to save readers from wading through everything: a neutral summary of the whole world's market day in one place. Build it from the three area reads you just wrote (reuse their verified facts and source urls; do not add new unverified claims).
- headline: one sentence, the world's market day in one line.
- points: 3–5 of the day's most important stories across all areas, most important first, each one plain sentence with its "area" field set to the market it moved ("us", "sg", "eu", or "my" for a Malaysia story you can source). Same source and kind rules as above.
- numbers: a cross-market strip from the area reads, only what was confirmed: sp500, stoxx600, sti, ust10, dxy, plus brent (Brent (US$/bbl)) and gold (Gold (US$/oz)) if a named source reports them.
- developments: the 1–4 global themes running across areas (e.g. a central-bank cycle, tariffs, the AI trade), with status as in step 4.
- calendar: the 3–5 most important events worldwide in the next 24 hours, in MYT; if there are fewer than 3, add the biggest ones from the next few days.
- for_malaysia: 1–3 sentences, desk inference, pulling the area lines together for the ringgit, rates and Bursa.
- covers: e.g. "All areas: US Wed 25 Nov close, Europe and Singapore Wed 25 Nov".
NEUTRAL SUMMARY: say what happened and the reasons reporters gave. Keep the desk's own reading to lines marked inference. No loaded words ("panic", "euphoria", "bloodbath") unless a reporter used them, and then attribute them.

## 7. Write and confirm
If reads/us-<today> already exists, keep its "us_open" field: copy it into your new us document. Write all four documents (us, sg, eu, gl) in ONE ArtifactData "batch" of "set" writes (pin if_version on any document that already exists). Then ArtifactData "query" collection "reads" where date == today and confirm four documents.

## 8. Finish
Finish with exactly one line (it becomes the push notification): the Global read's headline plus the link https://dailydesk.win/. If any read failed to write, say which.
