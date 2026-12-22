#!/usr/bin/env python3
"""dd_calendar.py: coming data releases and central-bank events with their official clock times, in MYT.

Reads four official schedules (each on its own; one failing never stops the others):
  dosm    Malaysia: CPI, producer prices, trade, industrial output, jobs, GDP (OpenDOSM's API)
  bea     US: GDP, personal income and outlays (PCE prices), international trade
  census  US: retail sales, housing starts, durable goods, new home sales
  fed     US: FOMC decisions, minutes and press conferences, speeches, testimony, industrial production

Prints one JSON object: "events" (time_myt, region, event, source, url), "usual_times" (the standard clock
time of events these schedules don't hold, for an event whose date a named source gives without a time) and
"missing" (source and reason for any schedule it could not read). Exit code 0 whenever it ran, 2 for a bad
argument. Standard library only, Python 3.8+.
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dd_numbers import DAYS, MONTHS, SourceError, _CFG, get_ok  # noqa: E402

MYT = dt.timedelta(hours=8)
SOURCES = ("dosm", "bea", "census", "fed")

DOSM_API = "https://api.data.gov.my/opendosm/?id=arc_dosm&limit=300&contains={}@release_date"
DOSM_PAGE = "https://open.dosm.gov.my/publications/upcoming"
DOSM_TYPES = ("cpi", "ppi", "trade", "mfg", "ipi", "lfs", "gdp", "bop")
BEA_JSON = "https://apps.bea.gov/API/signup/release_dates.json"
BEA_PAGE = "https://www.bea.gov/news/schedule"
BEA_NAMES = {"Gross Domestic Product": "US GDP",
             "Personal Income and Outlays": "US personal income and outlays, including PCE prices",
             "U.S. International Trade in Goods and Services": "US international trade"}
CENSUS_PAGE = "https://www.census.gov/economic-indicators/calendar-listview.html"
CENSUS_NAMES = (("Advance Monthly Sales for Retail", "US retail sales"),
                ("New Residential Construction", "US housing starts and building permits"),
                ("Advance Report on Durable Goods", "US durable goods orders"),
                ("New Residential Sales", "US new home sales"))
FED_JSON = "https://www.federalreserve.gov/json/calendar.json"
FED_PAGE = "https://www.federalreserve.gov/newsevents/calendar.htm"


# ---------- time ----------
def nth_sunday(year, month, n):
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def last_sunday(year, month):
    end = dt.date(year, month, 31)  # only used for March and October
    return end - dt.timedelta(days=(end.weekday() + 1) % 7)


def us_offset(d):
    """Hours from New York to MYT on a date: 12 in US summer time, 13 in winter."""
    return 12 if nth_sunday(d.year, 3, 2) <= d < nth_sunday(d.year, 11, 1) else 13


def eu_summer(d):
    return last_sunday(d.year, 3) <= d < last_sunday(d.year, 10)


def label(t):
    return "{} {} {}, {:02d}:{:02d}".format(DAYS[t.weekday()], t.day, MONTHS[t.month - 1], t.hour, t.minute)


def ny_to_myt(d, hour, minute):
    return dt.datetime(d.year, d.month, d.day, hour, minute) + dt.timedelta(hours=us_offset(d))


def months_between(start, end):
    out, y, m = [], start.year, start.month
    while (y, m) <= (end.year, end.month):
        out.append("{:04d}-{:02d}".format(y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# ---------- schedules: each returns [(myt datetime, region, event, source, url)] ----------
def load_json(url, name):
    try:
        return json.loads(get_ok(url).lstrip("\ufeff"))
    except ValueError:
        raise SourceError("{} did not return JSON".format(name))


def src_dosm(start, end):
    out = []
    for month in months_between(start, end):
        rows = load_json(DOSM_API.format(urllib.parse.quote(month)), "OpenDOSM")
        if not isinstance(rows, list):
            raise SourceError("OpenDOSM returned an unexpected body")
        for r in rows:
            try:
                if r["publication_type"] not in DOSM_TYPES:
                    continue
                t = dt.datetime.strptime(r["release_date"], "%Y-%m-%d %H:%M:%S")
                out.append((t, "MY", "Malaysia " + r["title_en"], "DOSM", DOSM_PAGE))
            except (KeyError, TypeError, ValueError):
                continue
    return out


def src_bea(start, end):
    data = load_json(BEA_JSON, "BEA")
    out = []
    for name, event in BEA_NAMES.items():
        entry = data.get(name) if isinstance(data, dict) else None
        for s in (entry or {}).get("release_dates", []):
            try:
                t = dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S+00:00") + MYT
            except (TypeError, ValueError):
                continue
            out.append((t, "US", event, "BEA", BEA_PAGE))
    if not out:
        raise SourceError("BEA's schedule has none of the expected releases")
    return out


_CENSUS_ROW = re.compile(r'<tr[^>]*>\s*<td[^>]*>\s*<a[^>]*>(.*?)</a>\s*</td>\s*<td[^>]*sorttable_customkey="(\d{12})"'
                         r'[^>]*>.*?</td>\s*<td[^>]*>.*?</td>\s*<td[^>]*>(.*?)</td>', re.S)


def src_census(start, end):
    out = []
    for name, key, period in _CENSUS_ROW.findall(get_ok(CENSUS_PAGE)):
        name = " ".join(html.unescape(name).split())
        event = next((e for prefix, e in CENSUS_NAMES if name.startswith(prefix)), None)
        if not event:
            continue
        try:
            d = dt.date(int(key[:4]), int(key[4:6]), int(key[6:8]))
            t = ny_to_myt(d, int(key[8:10]), int(key[10:12]))
        except ValueError:
            continue
        out.append((t, "US", "{}: {}".format(event, " ".join(period.split())), "US Census Bureau", CENSUS_PAGE))
    if not out:
        raise SourceError("the Census schedule has none of the expected releases")
    return out


_FED_TIME = re.compile(r"^(\d{1,2}):(\d{2}) ([ap])\.m\.$")


def fed_event(e):
    kind, title = e.get("type"), html.unescape(e.get("title") or "").strip()
    if kind == "FOMC":
        return {"FOMC Meeting": "FOMC rate decision", "FOMC Minutes": "FOMC minutes",
                "FOMC Press Conference": "FOMC press conference"}.get(title, title)
    if kind in ("Speeches", "Testimony"):
        topic = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(e.get("description") or "")))
        return "Fed: {}{}".format(title, " ({})".format(" ".join(topic.split())) if topic.strip() else "")
    if kind == "Beige" or title.startswith("Beige Book"):
        return "Fed Beige Book"
    if title.startswith("G.17"):
        return "US industrial production"
    return None


def src_fed(start, end):
    data = load_json(FED_JSON, "the Fed calendar")
    rows = data.get("events") if isinstance(data, dict) else data
    if not isinstance(rows, list) or not rows:
        raise SourceError("the Fed calendar returned an unexpected body")
    out = []
    for e in rows:
        m = _FED_TIME.match((e.get("time") or "").strip()) if isinstance(e, dict) else None
        event = fed_event(e) if m else None
        if not event:
            continue
        hour = int(m.group(1)) % 12 + (12 if m.group(3) == "p" else 0)
        for day in str(e.get("days") or "").split(","):
            try:
                d = dt.date(int(e["month"][:4]), int(e["month"][5:7]), int(day))
            except (KeyError, TypeError, ValueError):
                continue
            out.append((ny_to_myt(d, hour, int(m.group(2))), "US", event, "Federal Reserve", FED_PAGE))
    return out


FETCH = {"dosm": src_dosm, "bea": src_bea, "census": src_census, "fed": src_fed}


# ---------- standard times ----------
def usual_times(d):
    """The standard clock time, in MYT on date d, of events the schedules above don't hold."""
    us = us_offset(d)
    london, frankfurt = (7, 6) if eu_summer(d) else (8, 7)

    def at(hour, minute, offset):
        return "{:02d}:{:02d}".format((hour + offset) % 24, minute)
    return [
        {"region": "US", "event": "CPI, PPI, monthly jobs report, weekly jobless claims", "time": at(8, 30, us)},
        {"region": "US", "event": "ADP private payrolls", "time": at(8, 15, us)},
        {"region": "US", "event": "ISM surveys, JOLTS job openings", "time": at(10, 0, us)},
        {"region": "EU", "event": "ECB rate decision (press conference 30 minutes later)", "time": at(14, 15, frankfurt)},
        {"region": "EU", "event": "Bank of England rate decision", "time": at(12, 0, london)},
        {"region": "MY", "event": "BNM Monetary Policy Statement", "time": "15:00"},
        {"region": "MY", "event": "Bursa listings and index changes (start of trading)", "time": "09:00"},
        {"region": "CN", "event": "loan prime rates", "time": "09:00"},
        {"region": "CN", "event": "CPI and PPI", "time": "09:30"},
        {"region": "CN", "event": "monthly activity data (industrial output, retail sales) and GDP", "time": "10:00"},
        {"region": "JP", "event": "BoJ governor's press conference on decision day (the decision has no fixed time)",
         "time": "14:30"},
    ]


# ---------- run ----------
def run(start, end, sources=SOURCES):
    def one(name):
        try:
            return FETCH[name](start.date(), end.date()), None
        except SourceError as e:
            return [], str(e)
        except Exception as e:  # a surprise in one schedule never stops the others
            return [], "unexpected error: {}".format(e)
    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        results = list(pool.map(one, sources))
    seen, events = set(), []
    for rows, _ in results:
        for row in rows:
            if start <= row[0] < end and row[:3] not in seen:
                seen.add(row[:3])
                events.append(row)
    events.sort(key=lambda r: r[0])
    return {"v": 1, "from": label(start), "to": label(end),
            "events": [{"time_myt": label(t), "region": r, "event": e, "source": s, "url": u}
                       for t, r, e, s, u in events],
            "usual_times": usual_times(start.date()),
            "missing": [{"source": n, "reason": why} for n, (_, why) in zip(sources, results) if why]}


def dump(out):
    """JSON with one list entry per line, so the output stays short."""
    parts = []
    for k, v in out.items():
        if isinstance(v, list) and v:
            v = "[\n  " + ",\n  ".join(json.dumps(x, ensure_ascii=False) for x in v) + "\n ]"
        else:
            v = json.dumps(v, ensure_ascii=False)
        parts.append(" {}: {}".format(json.dumps(k), v))
    return "{\n" + ",\n".join(parts) + "\n}"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dd_calendar.py", description="Coming events with official times, in MYT.")
    ap.add_argument("--from", dest="start", help="first day, YYYY-MM-DD (default: from this moment in Malaysia)")
    ap.add_argument("--days", type=int, default=7, help="how many days ahead (default 7)")
    ap.add_argument("--timeout", type=float, default=20, help="seconds per request (default 20)")
    args = ap.parse_args(argv)
    try:
        start = (dt.datetime.strptime(args.start, "%Y-%m-%d") if args.start
                 else dt.datetime.utcnow().replace(second=0, microsecond=0) + MYT)
    except ValueError:
        print("error: --from must be YYYY-MM-DD", file=sys.stderr)
        return 2
    if not 1 <= args.days <= 60:
        print("error: --days must be 1 to 60", file=sys.stderr)
        return 2
    _CFG["timeout"] = args.timeout
    print(dump(run(start, start + dt.timedelta(days=args.days))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
