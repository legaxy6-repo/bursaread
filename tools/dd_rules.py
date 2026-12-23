#!/usr/bin/env python3
"""Rule checks for the Daily Desk reads: the parts of the independent check that code can do.

usage: python3 tools/dd_rules.py --data DIR --date YYYY-MM-DD --mode {am,us} [--no-bnm] [--bnm-timeout SECONDS]

Python standard library only (3.8+). Prints one JSON object on stdout. See tools/README.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

# Which read owns each number. Copied exactly from OWNER in site/build.py (the China and Japan reads have ended,
# but their keys stay so old reads can still be checked).
OWNER = {}
for _k in ("usdmyr", "sgdmyr", "cnymyr", "audmyr", "eurmyr", "gbpmyr", "jpymyr100", "opr", "myor", "klibor3m",
           "mgs3", "mgs5", "mgs10", "spread_bp", "klci", "cpo_3m", "brent", "gold"):
    OWNER[_k] = "my"
for _k in ("sp500", "nasdaq", "dow", "ust2", "ust10", "dxy", "fedfunds", "wti"):
    OWNER[_k] = "us"
for _k in ("nikkei", "topix", "usdjpy", "jgb10", "boj"):
    OWNER[_k] = "jp"
for _k in ("hsi", "shcomp", "csi300", "usdcny", "lpr1y"):
    OWNER[_k] = "cn"
for _k in ("sti", "usdsgd", "sora"):
    OWNER[_k] = "sg"
for _k in ("stoxx600", "dax", "ftse", "eurusd", "gbpusd", "bund10", "gilt10", "ecb", "boe"):
    OWNER[_k] = "eu"

COLLECTIONS = ("editions", "reads", "closes", "checks")
READ_AREAS = ("us", "sg", "eu", "gl")
FX_BASIS = "BNM 5pm middle rate (api.bnm.gov.my)"
# Seconds a BNM request may take; run() sets it from --bnm-timeout.
_CFG = {"timeout": 15.0}


# ---------- small helpers ----------
def isnum(x):
    """A number is an int or a float, never a bool."""
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def num_eq(a, b):
    return isnum(a) and isnum(b) and abs(a - b) < 1e-9


def s_eq(a, b):
    return isinstance(a, str) and isinstance(b, str) and a.strip() == b.strip()


def clip(s, n=140):
    s = "" if s is None else str(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def add_flag(out, sel, where, problem, severity, detail, item="", key=None, checked_url=None):
    f = {"doc": sel["doc"], "part": sel["part"], "where": where}
    if key is not None:
        f["key"] = key
    f.update({"item": clip(item), "problem": problem, "severity": severity, "detail": detail,
              "checked_url": checked_url})
    out["flags"].append(f)


def add_candidate(out, sel, where, item, rule, why):
    out["candidates"].append({"doc": sel["doc"], "part": sel["part"], "where": where, "item": clip(item),
                              "rule": rule, "why": why})


def row_item(row):
    return clip("{} {}".format(row.get("label") or row.get("key") or "", row.get("level")).strip())


# ---------- loading ----------
def load_docs(data_dir):
    """Read DIR/<collection>/<doc_id>.json. A file is the raw document or {"id": ..., "data": {...}}."""
    docs = {c: {} for c in COLLECTIONS}
    errors = []
    for c in COLLECTIONS:
        d = os.path.join(data_dir, c)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".json"):
                continue
            try:
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    j = json.load(fh)
                if isinstance(j, dict) and isinstance(j.get("data"), dict) and "id" in j:
                    j = j["data"]
                if not isinstance(j, dict):
                    raise ValueError("not a JSON object")
                docs[c][f[:-5]] = j
            except Exception as e:  # unreadable file: note it, carry on
                errors.append("load: {}/{}: {}".format(c, f, e))
    return docs, errors


def select_docs(docs, date, mode):
    """The documents to check: [{"doc", "part", "area", "data"}]; data is None when the document is missing."""
    sels = []
    if mode == "am":
        ed = docs.get("editions", {}).get(date)
        sels.append({"doc": "editions/" + date, "part": "main", "area": "my", "data": ed})
        bd = ed.get("bursa_date") if isinstance(ed, dict) else None
        if isinstance(bd, str) and bd:
            sels.append({"doc": "closes/" + bd, "part": "main", "area": "my",
                         "data": docs.get("closes", {}).get(bd)})
        for a in READ_AREAS:
            sels.append({"doc": "reads/{}-{}".format(a, date), "part": "main", "area": a,
                         "data": docs.get("reads", {}).get("{}-{}".format(a, date))})
    else:
        r = docs.get("reads", {}).get("us-" + date)
        # A read that has no us_open block yet counts as missing for this part.
        data = r if isinstance(r, dict) and isinstance(r.get("us_open"), dict) else None
        sels.append({"doc": "reads/us-" + date, "part": "us_open", "area": "us", "data": data})
    return sels


# ---------- walkers ----------
def _kind(sel):
    return sel["doc"].split("/", 1)[0]


def _lists(sel, spec):
    """spec: [(path_name, getter)] -> yields (path_name, list) for lists that exist."""
    data = sel.get("data")
    if not isinstance(data, dict):
        return
    for name, lst in spec(data):
        if isinstance(lst, list):
            yield name, lst


def rows(sel):
    """Board rows (dicts with a key): [(where, row)]."""
    kind = _kind(sel)
    if sel["part"] == "us_open":
        def spec(d):
            uo = d.get("us_open")
            return [("us_open.board", uo.get("board") if isinstance(uo, dict) else None)]
    elif kind == "editions":
        def spec(d):
            return [("fx", d.get("fx")), ("rates", d.get("rates")), ("markets", d.get("markets"))]
    elif kind == "reads":
        def spec(d):
            return [("numbers", d.get("numbers"))]
    else:
        return []
    out = []
    for name, lst in _lists(sel, spec):
        for i, r in enumerate(lst):
            if isinstance(r, dict) and isinstance(r.get("key"), str) and r["key"]:
                out.append(("{}[{}]".format(name, i), r))
    return out


def texts(sel):
    """Text items: [(where, item, text)]."""
    kind = _kind(sel)
    data = sel.get("data")
    if not isinstance(data, dict):
        return []
    out = []

    def add(name, lst, field):
        if isinstance(lst, list):
            for i, it in enumerate(lst):
                if isinstance(it, dict):
                    t = it.get(field)
                    out.append(("{}[{}]".format(name, i), it, t if isinstance(t, str) else ""))

    if sel["part"] == "us_open":
        uo = data.get("us_open")
        if isinstance(uo, dict):
            add("us_open.drivers", uo.get("drivers"), "text")
    elif kind == "editions":
        ot = data.get("one_thing")
        if isinstance(ot, dict):
            add("one_thing.steps", ot.get("steps"), "fact")
        secs = data.get("sections")
        if isinstance(secs, list):
            for i, s in enumerate(secs):
                if isinstance(s, dict):
                    add("sections[{}].points".format(i), s.get("points"), "text")
        add("calendar", data.get("calendar"), "event")
    elif kind == "reads":
        add("points", data.get("points"), "text")
        add("developments", data.get("developments"), "text")
        add("calendar", data.get("calendar"), "event")
    return out


def find_row(data, key, groups=("fx", "rates", "markets", "numbers")):
    """The first row with this key in the given groups of a document."""
    if not isinstance(data, dict):
        return None
    for g in groups:
        lst = data.get(g)
        if isinstance(lst, list):
            for r in lst:
                if isinstance(r, dict) and r.get("key") == key:
                    return r
    return None


def row_index(data, key, group):
    lst = data.get(group) if isinstance(data, dict) else None
    if isinstance(lst, list):
        for i, r in enumerate(lst):
            if isinstance(r, dict) and r.get("key") == key:
                return i
    return None


# ---------- rules ----------
# Each rule is rule_<name>(sel_list, docs, date, mode, out) and appends to out's lists.

def pct_tolerance(pct):
    """Reporters often round to one decimal (3.6% for 3.63%), so allow for the precision shown."""
    return 0.02 if round(pct, 1) != pct else 0.051


def rule_math(sels, docs, date, mode, out):
    for sel in sels:
        if sel["data"] is None:
            continue
        # (a) pct against chg and level
        for where, r in rows(sel):
            lv, chg, pct = r.get("level"), r.get("chg"), r.get("pct")
            if isnum(lv) and isnum(chg) and isnum(pct) and abs(lv - chg) > 1e-12:
                exp = chg / (lv - chg) * 100
                if abs(exp - pct) > pct_tolerance(pct):
                    add_flag(out, sel, where, "math", "error",
                             "pct is {} but chg/(level-chg) gives {:.2f}".format(pct, exp),
                             item=row_item(r), key=r["key"])
        # (b) the MGS-UST spread
        if _kind(sel) == "editions":
            ed = sel["data"]
            mgs, ust = find_row(ed, "mgs10", ("rates",)), find_row(ed, "ust10", ("rates",))
            spr = find_row(ed, "spread_bp", ("rates",))
            if spr and mgs and ust and isnum(spr.get("level")) and isnum(mgs.get("level")) \
                    and isnum(ust.get("level")):
                exp = round((mgs["level"] - ust["level"]) * 100)
                if not num_eq(spr["level"], exp):
                    add_flag(out, sel, "rates[{}]".format(row_index(ed, "spread_bp", "rates")), "math", "error",
                             "spread is {} but (mgs10 - ust10) x 100 gives {}".format(spr["level"], exp),
                             item=row_item(spr), key="spread_bp")
            # (c) chg_bp against the previous close: a candidate only, the earlier row may be the wrong one
            bd = ed.get("bursa_date")
            if isinstance(bd, str):
                for where, r in rows(sel):
                    k = r["key"]
                    if k in ("mgs3", "mgs5", "mgs10", "ust2", "ust10") and isnum(r.get("level")) \
                            and isnum(r.get("chg_bp")):
                        prev_date = max((i for i, c in docs.get("closes", {}).items()
                                         if isinstance(i, str) and i < bd and isinstance(c, dict)
                                         and isnum(c.get(k))), default=None)
                        if prev_date is None:
                            continue
                        exp = round((r["level"] - docs["closes"][prev_date][k]) * 100)
                        if abs(exp - r["chg_bp"]) > 1:
                            add_candidate(out, sel, where, row_item(r), "chg_bp",
                                          "chg_bp {} vs {} from the {} close".format(r["chg_bp"], exp, prev_date))
        elif _kind(sel) == "closes":
            c = sel["data"]
            if all(isnum(c.get(k)) for k in ("spread_bp", "mgs10", "ust10")):
                exp = round((c["mgs10"] - c["ust10"]) * 100)
                if not num_eq(c["spread_bp"], exp):
                    add_flag(out, sel, "closes.spread_bp", "math", "error",
                             "spread is {} but (mgs10 - ust10) x 100 gives {}".format(c["spread_bp"], exp),
                             item="spread_bp {}".format(c["spread_bp"]))


CLOSES_FIELDS = ("usdmyr", "sgdmyr", "cnymyr", "audmyr", "eurmyr", "gbpmyr", "jpymyr100", "dxy", "myor", "mgs3",
                 "mgs5", "mgs10", "ust2", "ust10", "spread_bp", "sp500", "brent", "cpo_3m", "gold", "klci")


def rule_closes(sels, docs, date, mode, out):
    if mode != "am":
        return
    ed_sel = next((s for s in sels if _kind(s) == "editions"), None)
    cl_sel = next((s for s in sels if _kind(s) == "closes"), None)
    if not ed_sel or not cl_sel or ed_sel["data"] is None or cl_sel["data"] is None:
        return
    ed, cl = ed_sel["data"], cl_sel["data"]
    pairs = [(f, find_row(ed, f, ("fx", "rates", "markets")), "level") for f in CLOSES_FIELDS]
    pairs.append(("klci_chg", find_row(ed, "klci", ("markets",)), "chg"))
    for field, row, attr in pairs:
        v = cl.get(field)
        if not isnum(v):
            continue  # a null closes value is never flagged
        e = row.get(attr) if isinstance(row, dict) else None
        if not num_eq(v, e):
            add_flag(out, cl_sel, "closes." + field, "closes_mismatch", "error",
                     "History row has {}; the edition has {}".format(v, e if isnum(e) else "no figure"),
                     item="{} {}".format(field, v))
    if cl.get("fx_basis") != FX_BASIS:
        add_flag(out, cl_sel, "closes.fx_basis", "closes_mismatch", "error",
                 "fx_basis is {!r}; it must be exactly {!r}".format(cl.get("fx_basis"), FX_BASIS),
                 item="fx_basis {}".format(cl.get("fx_basis")))


def _same(a, b):
    if a is None and b is None:
        return True
    if isnum(a) and isnum(b):
        return num_eq(a, b)
    if isinstance(a, str) and isinstance(b, str):
        return s_eq(a, b)
    return a == b


def rule_owner(sels, docs, date, mode, out):
    if mode != "am":
        return
    for sel in sels:
        if sel["data"] is None:
            continue
        for where, r in rows(sel):
            key = r["key"]
            owner = OWNER.get(key)
            if owner is None or owner == sel["area"]:
                continue
            if owner == "my":
                owner_doc, od = "editions/" + date, docs.get("editions", {}).get(date)
            else:
                owner_doc, od = "reads/{}-{}".format(owner, date), docs.get("reads", {}).get("{}-{}".format(owner, date))
            orow = find_row(od, key)
            if orow is None:
                continue
            diffs = ["{} {} here, {} in {}".format(f, r.get(f), orow.get(f), owner_doc)
                     for f in ("level", "chg", "pct", "chg_bp", "as_of") if not _same(r.get(f), orow.get(f))]
            if diffs:
                sev = "warning" if sel["area"] == "gl" and key in ("brent", "gold") else "error"
                add_flag(out, sel, where, "owner_mismatch", sev, "; ".join(diffs), item=row_item(r), key=key)


_VIA = re.compile(r"^(.*?)\s*\(via [^)]*\)$")


def rule_spread(sels, docs, date, mode, out):
    for sel in sels:
        if sel["data"] is None:
            continue
        counts, first = {}, {}
        total = 0
        for _where, it, _t in texts(sel):
            if it.get("kind") != "reported":
                continue
            src = it.get("source")
            outlet = src.strip() if isinstance(src, str) else ""
            m = _VIA.match(outlet)
            if m:
                outlet = m.group(1)
            low = outlet.lower()
            first.setdefault(low, outlet)
            counts[low] = counts.get(low, 0) + 1
            total += 1
        if total >= 4:
            top = max(counts, key=lambda k: counts[k])  # first outlet seen wins a tie
            if counts[top] > total / 2:
                add_flag(out, sel, "read", "source_spread", "warning",
                         "More than half of this read's reported lines come from one outlet.",
                         item="{}: {} of {} reported lines".format(first[top], counts[top], total))


_GAP_WORDS = re.compile(r"\b(tools?|sessions?|network|proxy|blocked|fetch(ed)?|webfetch|websearch|curl|playwright|api|"
                        r"time[d ]?out|rate.?limit|unreachable|could(n't| not) (reach|access|open)|403|404|"
                        r"paywall(ed)?)\b", re.I)


def rule_gaps(sels, docs, date, mode, out):
    for sel in sels:
        data = sel["data"]
        if data is None:
            continue
        if sel["part"] == "us_open":
            name, lst = "us_open.gaps", (data.get("us_open") or {}).get("gaps")
        else:
            name, lst = "gaps", data.get("gaps")
        if not isinstance(lst, list):
            continue
        for i, g in enumerate(lst):
            if isinstance(g, str) and _GAP_WORDS.search(g):
                add_flag(out, sel, "{}[{}]".format(name, i), "gap_wording", "warning",
                         "Gaps lines say what is missing, not why a tool failed.", item=g)


ALLOWED = ("bernama.com thestar.com.my theedgemalaysia.com nst.com.my freemalaysiatoday.com businesstoday.com.my "
           "malaymail.com bnm.gov.my dosm.gov.my bursamalaysia.com sc.com.my apnews.com reuters.com cnbc.com ft.com "
           "wsj.com marketwatch.com bloomberg.com scmp.com caixinglobal.com nikkei.com japantimes.co.jp "
           "businesstimes.com.sg straitstimes.com channelnewsasia.com federalreserve.gov treasury.gov bls.gov bea.gov "
           "census.gov dol.gov sec.gov ecb.europa.eu europa.eu bundesbank.de bankofengland.co.uk ons.gov.uk boj.or.jp mof.go.jp "
           "stat.go.jp mas.gov.sg singstat.gov.sg mti.gov.sg pbc.gov.cn stats.gov.cn mof.gov.my").split()
BANNED = ("substack.com yahoo.com investing.com news.google.com reddit.com i3investor.com klsescreener.com x.com "
          "twitter.com tiktok.com youtube.com facebook.com medium.com tradingview.com polymarket.com kalshi.com "
          "rakutentrade.my").split()


def _host_in(host, domains):
    return any(host == d or host.endswith("." + d) for d in domains)


def _items(sel):
    """Rows and text items of a doc as (where, item, display, key)."""
    for where, r in rows(sel):
        yield where, r, row_item(r), r["key"]
    for where, it, t in texts(sel):
        yield where, it, t, None


def rule_domains(sels, docs, date, mode, out):
    for sel in sels:
        if sel["data"] is None:
            continue
        for where, it, disp, key in _items(sel):
            url = it.get("url")
            if not isinstance(url, str) or not url.strip():
                continue
            try:
                host = (urllib.parse.urlparse(url.strip()).hostname or "").lower()
            except ValueError:
                host = ""
            if host.startswith("www."):
                host = host[4:]
            if not host:
                continue
            if _host_in(host, BANNED):
                add_flag(out, sel, where, "source_not_allowed", "error",
                         "{} is a source the desk never uses.".format(host), item=disp, key=key, checked_url=url)
            elif not _host_in(host, ALLOWED):
                add_candidate(out, sel, where, disp, "domain",
                              "not on the allowed list; flag only if it isn't a primary source")


def rule_format(sels, docs, date, mode, out):
    for sel in sels:
        if sel["data"] is None:
            continue
        for where, r in rows(sel):
            url, src = r.get("url"), r.get("source")
            if isinstance(url, str) and url.strip() and not url.startswith("https://"):
                add_candidate(out, sel, where, row_item(r), "format", "link is not https")
            # a row with no figure at all has nothing to verify
            if not any(isnum(r.get(f)) for f in ("level", "chg", "pct", "chg_bp")):
                continue
            if url is None and s_eq(src, "Alpha Vantage"):
                out["unverifiable"].append({"doc": sel["doc"], "part": sel["part"], "where": where,
                                            "item": row_item(r), "reason": "live data feed, no page to check"})
            elif url is None and not (s_eq(src, "Alpha Vantage") or s_eq(src, "Desk calc")):
                add_candidate(out, sel, where, row_item(r), "format", "number has no link")
        for where, it, t in texts(sel):
            url, kind = it.get("url"), it.get("kind")
            if isinstance(url, str) and url.strip() and not url.startswith("https://"):
                add_candidate(out, sel, where, t, "format", "link is not https")
            if kind == "reported" and not (isinstance(url, str) and url.strip()):
                add_candidate(out, sel, where, t, "format", "reported line has no link")
            elif kind == "inference" and (url is not None or not s_eq(it.get("source"), "Desk inference")):
                add_flag(out, sel, where, "inference_mislabelled", "warning",
                         "Inference lines carry source 'Desk inference' and no link.", item=t)


_MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_DAY = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_DAY_FULL = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
# "time not stated" is the writers' standard wording for an event with no known time (see the writer prompts).
_TIME = re.compile(r"^(Mon|Tue|Wed|Thu|Fri|Sat|Sun) (\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
                   r"(?:, (?:(\d{1,2}):(\d{2})|time not stated))?$")


def rule_calendar(sels, docs, date, mode, out):
    doc_y, doc_m = int(date[:4]), int(date[5:7])
    for sel in sels:
        data = sel["data"]
        if data is None:
            continue
        if sel["part"] == "us_open":
            name, lst = "us_open.watch", (data.get("us_open") or {}).get("watch")
        else:
            name, lst = "calendar", data.get("calendar")
        if not isinstance(lst, list):
            continue
        for i, ev in enumerate(lst):
            if not isinstance(ev, dict) or not isinstance(ev.get("time_myt"), str):
                continue
            where, t = "{}[{}]".format(name, i), ev["time_myt"].strip()
            item = clip("{} {}".format(t, ev.get("event", "")))
            m = _TIME.match(t)
            if not m:
                add_candidate(out, sel, where, item, "calendar", "time_myt isn't in 'Ddd D Mon, HH:MM' form")
                continue
            wd, day, mon = m.group(1), int(m.group(2)), _MON.index(m.group(3)) + 1
            year = doc_y + (1 if doc_m == 12 and mon == 1 else -1 if doc_m == 1 and mon == 12 else 0)
            try:
                actual = dt.date(year, mon, day).weekday()
            except ValueError:
                add_candidate(out, sel, where, item, "calendar", "{} {} {} isn't a real date".format(day, m.group(3), year))
                continue
            if _DAY[actual] != wd:
                add_flag(out, sel, where, "calendar", "warning",
                         "{} {} {} is a {}".format(day, m.group(3), year, _DAY_FULL[actual]), item=item)


_ADVICE = re.compile(r"\b(should (buy|sell|hold|consider)|price target|target price|we recommend|"
                     r"(readers|customers|investors) should|time to (buy|sell)|good time to (buy|sell))\b", re.I)


def _free_text(sel):
    d = sel["data"]
    out = []
    if sel["part"] == "us_open":
        uo = d.get("us_open")
        if isinstance(uo, dict):
            out += [("us_open.setup", uo.get("setup")), ("us_open.for_tomorrow", uo.get("for_tomorrow"))]
    else:
        desk, learn = d.get("desk"), d.get("learn")
        out += [("headline", d.get("headline")), ("numbers_note", d.get("numbers_note")),
                ("for_malaysia", d.get("for_malaysia")),
                ("desk.question", desk.get("question") if isinstance(desk, dict) else None),
                ("desk.explain", desk.get("explain") if isinstance(desk, dict) else None),
                ("learn.body", learn.get("body") if isinstance(learn, dict) else None),
                ("learn.answer", learn.get("answer") if isinstance(learn, dict) else None)]
    out += [(w, t) for w, _it, t in texts(sel)]
    return [(w, t) for w, t in out if isinstance(t, str)]


def rule_advice(sels, docs, date, mode, out):
    for sel in sels:
        if sel["data"] is None:
            continue
        for where, text in _free_text(sel):
            for m in _ADVICE.finditer(text):
                add_candidate(out, sel, where, text[max(0, m.start() - 60):], "advice", "may read as advice")


BNM_API = "https://api.bnm.gov.my/public"
BNM_CURRENCIES = (("USD", "usdmyr", 1), ("SGD", "sgdmyr", 1), ("CNY", "cnymyr", 1), ("AUD", "audmyr", 1),
                  ("EUR", "eurmyr", 1), ("GBP", "gbpmyr", 1), ("JPY", "jpymyr100", 100))
_FAILED = object()


def rule_bnm(sels, docs, date, mode, out):
    if mode != "am":
        return
    timeout = _CFG["timeout"]
    ed_sel = next((s for s in sels if _kind(s) == "editions"), None)
    cl_sel = next((s for s in sels if _kind(s) == "closes"), None)
    ed = ed_sel["data"] if ed_sel else None
    d0 = ed.get("bursa_date") if isinstance(ed, dict) else None
    if not isinstance(d0, str):
        return
    d0_date = dt.datetime.strptime(d0, "%Y-%m-%d").date()
    cl = cl_sel["data"] if cl_sel else None
    memo = {}

    def rate(code, unit, d):
        """BNM's 5pm middle rate for one day, per `unit` units; None if there is none; _FAILED on an error."""
        if (code, d) not in memo:
            try:
                j = fetch_json("{}/exchange-rate/{}/date/{}?session=1700&quote=rm".format(BNM_API, code, d), timeout)
                v = None
                data = j.get("data") if isinstance(j, dict) else None
                rt = data.get("rate") if isinstance(data, dict) else None
                if isinstance(rt, dict) and rt.get("date") == d and isnum(rt.get("middle_rate")):
                    v = rt["middle_rate"]
                    if isnum(data.get("unit")) and data["unit"] != unit and data["unit"] != 0:
                        v = v * (unit / data["unit"])
                memo[(code, d)] = v
            except Exception as e:
                out["errors"].append("bnm: {} {}: {}".format(code, d, e))
                memo[(code, d)] = _FAILED
        return memo[(code, d)]

    def check(sel, where, key, claimed_level, claimed_chg, m0, m1, prev_date, source_word, url):
        """Compare a level (and a change) with BNM; flag the differences or note a verified figure."""
        flagged = False
        if isnum(claimed_level) and abs(claimed_level - round(m0, 4)) > 0.00005:
            add_flag(out, sel, where, "number_differs", "error",
                     "BNM 5pm middle for {} is {:.4f}; the {} says {}".format(d0, m0, source_word, claimed_level),
                     item="{} {}".format(key, claimed_level), key=key if sel is ed_sel else None,
                     checked_url=url)
            flagged = True
        if isnum(claimed_chg) and m1 is not None and abs(claimed_chg - round(m0 - m1, 4)) > 0.00005:
            add_flag(out, sel, where, "number_differs", "error",
                     "BNM change vs {} is {:+.4f}; the {} says {}".format(prev_date, m0 - m1, source_word,
                                                                          claimed_chg),
                     item="{} {}".format(key, claimed_chg), key=key if sel is ed_sel else None, checked_url=url)
            flagged = True
        if not flagged and isnum(claimed_level):
            out["verified"].append({"doc": sel["doc"], "part": sel["part"], "where": where, "key": key,
                                    "source": "BNM API"})

    for code, key, unit in BNM_CURRENCIES:
        m0 = rate(code, unit, d0)
        if m0 is None or m0 is _FAILED:
            continue
        url = "{}/exchange-rate/{}/date/{}?session=1700&quote=rm".format(BNM_API, code, d0)
        m1, prev_date = None, None
        for k in range(1, 8):  # the previous rate: look back at most 7 days
            pd = (d0_date - dt.timedelta(days=k)).isoformat()
            v = rate(code, unit, pd)
            if v is _FAILED:
                break
            if v is not None:
                m1, prev_date = v, pd
                break
        row = find_row(ed, key, ("fx",))
        if row is not None:
            check(ed_sel, "fx[{}]".format(row_index(ed, key, "fx")), key, row.get("level"), row.get("chg"),
                  m0, m1, prev_date, "read", url)
        if isinstance(cl, dict) and isnum(cl.get(key)):
            check(cl_sel, "closes." + key, key, cl.get(key), None, m0, m1, prev_date, "history row", url)

    opr = find_row(ed, "opr", ("rates",))
    if opr is not None and isnum(opr.get("level")):
        url = BNM_API + "/opr"
        try:
            j = fetch_json(url, timeout)
            data = j.get("data") if isinstance(j, dict) else None
            lvl = data.get("new_opr_level") if isinstance(data, dict) else None
            if isnum(lvl):
                where = "rates[{}]".format(row_index(ed, "opr", "rates"))
                if abs(opr["level"] - lvl) > 1e-9:
                    add_flag(out, ed_sel, where, "number_differs", "error",
                             "BNM's OPR is {}; the read says {}".format(lvl, opr["level"]),
                             item=row_item(opr), key="opr", checked_url=url)
                else:
                    out["verified"].append({"doc": ed_sel["doc"], "part": ed_sel["part"], "where": where,
                                            "key": "opr", "source": "BNM API"})
        except Exception as e:
            out["errors"].append("bnm: opr: {}".format(e))


RULES = [("math", rule_math), ("closes", rule_closes), ("owner", rule_owner), ("spread", rule_spread),
         ("gaps", rule_gaps), ("domains", rule_domains), ("format", rule_format), ("calendar", rule_calendar),
         ("advice", rule_advice), ("bnm", rule_bnm)]


def fetch_json(url, timeout):
    """GET a BNM API url. None on HTTP 404 or a body without "data"; any other failure raises."""
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.BNM.API.v1+json",
                                               "User-Agent": "curl/8.5.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    j = json.loads(body)
    if not isinstance(j, dict) or "data" not in j:
        return None
    return j


# ---------- run ----------
def run(docs, date, mode, bnm, timeout):
    _CFG["timeout"] = timeout
    sels = select_docs(docs, date, mode)
    out = {"v": 1, "date": date, "mode": mode,
           "docs": [{"doc": s["doc"], "part": s["part"], "found": s["data"] is not None,
                     "items": len(rows(s)) + len(texts(s))} for s in sels],
           "flags": [], "candidates": [], "verified": [], "unverifiable": [], "rules_run": [], "errors": []}
    for name, fn in RULES:
        if name == "bnm" and not bnm:
            continue
        out["rules_run"].append(name)
        try:
            fn(sels, docs, date, mode, out)
        except Exception as e:  # one broken rule never stops the others
            out["errors"].append("{}: {}".format(name, e))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dd_rules.py", description="Rule checks for the Daily Desk reads.")
    ap.add_argument("--data", required=True, help="folder with editions/, reads/, closes/ and optionally checks/")
    ap.add_argument("--date", required=True, help="the reads' date, YYYY-MM-DD")
    ap.add_argument("--mode", required=True, choices=("am", "us"))
    ap.add_argument("--no-bnm", action="store_true", help="skip the BNM API checks")
    ap.add_argument("--bnm-timeout", type=float, default=15, help="seconds per BNM request (default 15)")
    args = ap.parse_args(argv)  # a bad argument exits with code 2
    try:
        dt.datetime.strptime(args.date, "%Y-%m-%d")
    except ValueError:
        print("error: --date must be YYYY-MM-DD", file=sys.stderr)
        return 2
    if not os.path.isdir(args.data):
        print("error: --data folder not found: {}".format(args.data), file=sys.stderr)
        return 2
    docs, errors = load_docs(args.data)
    out = run(docs, args.date, args.mode, not args.no_bnm, args.bnm_timeout)
    out["errors"] = errors + out["errors"]
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
