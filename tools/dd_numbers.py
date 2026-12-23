#!/usr/bin/env python3
"""dd_numbers.py: fetch the fixed-URL numbers the Daily Desk writers used to look up by hand.

Groups (each is fetched independently; one failing never stops the others):
  bnm  ringgit rates (USD, SGD, CNY, AUD, EUR, GBP, JPY per 100) and the OPR, from BNM's Open API
  ust  UST 2Y and 10Y from the US Treasury's daily par yield curve
  ecb  EUR/USD reference rate, USD/SGD worked out from two ECB reference rates, and the ECB deposit facility
       rate, from the ECB data portal
  bund Bund 10Y: the Bundesbank's daily yield on the current 10-year federal bond
  jgb  JGB 10Y from Japan's Ministry of Finance
  mgs  MGS 3Y, 5Y and 10Y benchmark closing yields, from BNM's open data (posted about 18:30 the same day)
  myor MYOR, from BNM's open data (a day's rate is posted the next business day)

Prints one JSON object: "numbers" (rows shaped like the board rows: key, label, level, chg/pct or chg_bp,
as_of, source, url, plus obs_date and prior_date so the writer can check the session) and "missing"
(key and reason for anything it could not get). Exit code 0 whenever it ran, 2 for a bad argument.
Standard library only, Python 3.8+.
"""
import argparse
import csv
import datetime as dt
import io
import json
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

UA = "curl/8.5.0"  # the same client string dd_rules.py uses; BNM's firewall refuses unknown ones
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
GROUPS = ("bnm", "ust", "ecb", "bund", "jgb", "mgs", "myor")
_CFG = {"timeout": 20}

BNM_API = "https://api.bnm.gov.my/public"
BNM_ACCEPT = "application/vnd.BNM.API.v1+json"
BNM_CURRENCIES = (("USD", "usdmyr", "USD/MYR", 1), ("SGD", "sgdmyr", "SGD/MYR", 1), ("CNY", "cnymyr", "CNY/MYR", 1),
                  ("AUD", "audmyr", "AUD/MYR", 1), ("EUR", "eurmyr", "EUR/MYR", 1), ("GBP", "gbpmyr", "GBP/MYR", 1),
                  ("JPY", "jpymyr100", "JPY/MYR (per 100)", 100))
BNM_LOOKBACK = 7  # days to walk back to the latest published rate, and again to the one before it

UST_BASE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
ECB_FX_FILE = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"  # tried first: the API often times out
ECB_API = "https://data-api.ecb.europa.eu/service/data/"
ECB_FX_PAGE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/eurofxref-graph-usd.en.html"
ECB_ALL_FX_PAGE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"
ECB_RATES_PAGE = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html"
BUND_API = "https://api.statistiken.bundesbank.de/rest/data/BBSSY/D.REN.EUR.A630.000000WT1010.A?format=csv&lang=en"
BUND_LINK = BUND_API + "&lastNObservations=10"  # opens for anyone and states the figure
JGB_URL = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"
JGB_ALL_URL = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv"


BNM_DATA = "https://data.bnm.gov.my/dataset/"
MGS_URL = BNM_DATA + "benchmark_yields_daily.csv"
MYOR_URL = BNM_DATA + "myor_daily.csv"


class SourceError(Exception):
    pass


# ---------- small helpers ----------
def http_get(url, accept=None):
    """-> (status, text). An HTTP error status is returned, not raised; a network failure raises SourceError."""
    headers = {"User-Agent": UA}
    if accept:
        headers["Accept"] = accept
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=_CFG["timeout"]) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except (urllib.error.URLError, OSError) as e:
        raise SourceError("network error: {}".format(e))


def get_ok(url, accept=None):
    status, text = http_get(url, accept)
    if status != 200:
        raise SourceError("HTTP {} from {}".format(status, url.split("?")[0]))
    return text


def day_label(d):
    return "{} {} {}".format(DAYS[d.weekday()], d.day, MONTHS[d.month - 1])


def short_day(d):
    return "{} {}".format(d.day, MONTHS[d.month - 1])


def isnum(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def move(level, prior, places=4):
    """chg and pct of level against prior, rounded; both None when there is no prior."""
    if prior is None:
        return None, None
    chg = round(level - prior, places)
    pct = round(chg / prior * 100, 2) if prior else None
    return chg, pct


def bp(level, prior, places=0):
    """Change in basis points between two yields quoted in percent; None when there is no prior."""
    if prior is None:
        return None
    v = round((level - prior) * 100, places)
    return int(v) if v == int(v) else v


# ---------- BNM ----------
def bnm_rate(code, unit, d):
    """BNM's 5pm middle rate for one currency on one date, per `unit` units; None when there is no record."""
    url = "{}/exchange-rate/{}/date/{}?session=1700&quote=rm".format(BNM_API, code, d.isoformat())
    status, text = http_get(url, BNM_ACCEPT)
    if status == 404:
        return None
    if status != 200:
        raise SourceError("HTTP {} from BNM's exchange-rate API".format(status))
    try:
        j = json.loads(text)
    except ValueError:
        raise SourceError("BNM's exchange-rate API did not return JSON")
    data = j.get("data") if isinstance(j, dict) else None
    rate = data.get("rate") if isinstance(data, dict) else None
    if not isinstance(rate, dict) or rate.get("date") != d.isoformat() or not isnum(rate.get("middle_rate")):
        return None
    v = rate["middle_rate"]
    if isnum(data.get("unit")) and data["unit"] not in (0, unit):
        v = v * (unit / float(data["unit"]))
    return v


def bnm_latest(code, unit, start):
    """(date, rate) of the newest published rate on or before `start`, looking back BNM_LOOKBACK days."""
    for k in range(BNM_LOOKBACK + 1):
        d = start - dt.timedelta(days=k)
        v = bnm_rate(code, unit, d)
        if v is not None:
            return d, v
    return None, None


def group_bnm(asof):
    numbers, missing = [], []
    d0, _ = bnm_latest("USD", 1, asof)
    if d0 is None:
        return numbers, [{"key": k, "reason": "BNM has no rate in the last {} days".format(BNM_LOOKBACK)}
                         for _, k, _, _ in BNM_CURRENCIES] + [opr_missing_placeholder()]
    d1, _ = bnm_latest("USD", 1, d0 - dt.timedelta(days=1))
    for code, key, label, unit in BNM_CURRENCIES:
        try:
            v0 = bnm_rate(code, unit, d0)
            v1 = bnm_rate(code, unit, d1) if d1 else None
        except SourceError as e:
            missing.append({"key": key, "reason": str(e)})
            continue
        if v0 is None:
            missing.append({"key": key, "reason": "BNM has no {} rate for {}".format(code, d0.isoformat())})
            continue
        chg, pct = move(round(v0, 4), round(v1, 4) if v1 is not None else None)
        numbers.append({"key": key, "label": label, "level": round(v0, 4), "chg": chg, "pct": pct,
                        "obs_date": d0.isoformat(), "prior_date": d1.isoformat() if d1 and v1 is not None else None,
                        "as_of": "{}, BNM 5pm middle".format(short_day(d0)), "source": "BNM",
                        "url": "https://www.bnm.gov.my/exchange-rates"})
    try:
        numbers.append(bnm_opr())
    except SourceError as e:
        missing.append({"key": "opr", "reason": str(e)})
    return numbers, missing


def opr_missing_placeholder():
    return {"key": "opr", "reason": "not fetched: no BNM exchange-rate data"}


def bnm_opr():
    status, text = http_get(BNM_API + "/opr", BNM_ACCEPT)
    if status != 200:
        raise SourceError("HTTP {} from BNM's OPR API".format(status))
    try:
        data = json.loads(text).get("data")
        level, when, change = data["new_opr_level"], data["date"], data.get("change_in_opr")
        d = dt.date.fromisoformat(when)
    except (ValueError, KeyError, TypeError, AttributeError):
        raise SourceError("BNM's OPR API returned an unexpected body")
    if not isnum(level):
        raise SourceError("BNM's OPR API returned no level")
    chg_bp = int(round(change * 100)) if isnum(change) else None
    verb = "" if chg_bp is None else (" (held)" if chg_bp == 0 else " ({:+d}bp)".format(chg_bp))
    url = "https://www.bnm.gov.my/-/monetary-policy-statement-{:02d}{:02d}{}".format(d.day, d.month, d.year)
    try:  # the statement url follows BNM's pattern; use it only if the page really opens
        ok = http_get(url)[0] == 200
    except SourceError:
        ok = False
    return {"key": "opr", "label": "OPR", "level": level, "unit": "%", "chg_bp": chg_bp, "obs_date": when,
            "as_of": "MPC {} {} {}{}".format(d.day, MONTHS[d.month - 1], d.year, verb), "source": "BNM",
            "url": url if ok else None,
            "url_note": None if ok else "the Monetary Policy Statement url could not be confirmed; find it or leave the url null"}


# ---------- US Treasury ----------
def ust_csv_url(year):
    return (UST_BASE + "daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve"
            "&field_tdr_date_value={y}&page&_format=csv").format(y=year)


def ust_page_url(d):
    return UST_BASE + "TextView?type=daily_treasury_yield_curve&field_tdr_date_value_month={:04d}{:02d}".format(
        d.year, d.month)


def parse_ust(text, asof):
    """-> [(date, {"2 Yr": 4.81, "10 Yr": 4.99})] newest first, only dates on or before asof."""
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            d = dt.datetime.strptime((row.get("Date") or "").strip(), "%m/%d/%Y").date()
        except ValueError:
            continue
        if d > asof:
            continue
        vals = {}
        for col in ("2 Yr", "10 Yr"):
            try:
                vals[col] = float(row[col])
            except (KeyError, TypeError, ValueError):
                pass
        if vals:
            out.append((d, vals))
    out.sort(key=lambda r: r[0], reverse=True)
    return out


def group_ust(asof):
    rows = parse_ust(get_ok(ust_csv_url(asof.year)), asof)
    if len(rows) < 2:  # the first trading day of the year: the prior row is in last year's file
        try:
            rows += parse_ust(get_ok(ust_csv_url(asof.year - 1)), asof)
        except SourceError:
            pass
        rows.sort(key=lambda r: r[0], reverse=True)
    numbers, missing = [], []
    for key, col, label in (("ust2", "2 Yr", "UST 2Y"), ("ust10", "10 Yr", "UST 10Y")):
        series = [(d, v[col]) for d, v in rows if col in v]
        if not series:
            missing.append({"key": key, "reason": "no {} row on or before {}".format(label, asof.isoformat())})
            continue
        d0, l0 = series[0]
        d1, l1 = series[1] if len(series) > 1 else (None, None)
        as_of = "{} par yield curve".format(day_label(d0))
        if d1:
            as_of += ", vs {:.2f}% on {}".format(l1, day_label(d1))
        numbers.append({"key": key, "label": label, "level": l0, "unit": "%", "chg_bp": bp(l0, l1),
                        "obs_date": d0.isoformat(), "prior_date": d1.isoformat() if d1 else None,
                        "as_of": as_of, "source": "US Treasury", "url": ust_page_url(d0)})
    return numbers, missing


# ---------- ECB ----------
def parse_ecb(text):
    """-> [(date, value)] oldest first, from the ECB data portal's csvdata format."""
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        try:
            out.append((dt.date.fromisoformat(row["TIME_PERIOD"]), float(row["OBS_VALUE"])))
        except (KeyError, TypeError, ValueError):
            continue
    out.sort(key=lambda r: r[0])
    return out


def parse_ecb_file(text):
    """-> {"USD": [(date, rate per euro)], "SGD": [...]} oldest first, from the ECB's 90-day reference rate file."""
    out = {"USD": [], "SGD": []}
    try:
        root = ET.fromstring(text.encode("utf-8"))
    except ET.ParseError as e:
        raise SourceError("the ECB rate file could not be read: {}".format(e))
    for day in root.iter():
        if not day.get("time"):
            continue
        for c in day:
            if c.get("currency") in out:
                try:
                    out[c.get("currency")].append((dt.date.fromisoformat(day.get("time")), float(c.get("rate"))))
                except (TypeError, ValueError):
                    continue
    for s in out.values():
        s.sort(key=lambda r: r[0])
    return out


def ecb_fx(asof):
    """USD and SGD per euro up to asof: from the ECB's rate file, or from its API when the file can't be used."""
    try:
        out = {k: [r for r in s if r[0] <= asof] for k, s in parse_ecb_file(get_ok(ECB_FX_FILE)).items()}
        if all(len(s) > 1 for s in out.values()):
            return out
    except SourceError:
        pass
    out = {}
    for code in ("USD", "SGD"):
        url = ECB_API + "EXR/D.{}.EUR.SP00.A?lastNObservations=5&endPeriod={}&format=csvdata".format(code, asof.isoformat())
        try:
            out[code] = parse_ecb(get_ok(url))
        except SourceError as e:
            out[code] = e
    return out


def series(fx, code):
    s = fx[code]
    if isinstance(s, SourceError):
        raise s
    if not s:
        raise SourceError("the ECB returned no EUR/{} observations".format(code))
    return s


def usdsgd_row(fx):
    """USD/SGD as a cross rate: SGD per euro divided by USD per euro, both ECB reference rates of the same day."""
    usd = dict(series(fx, "USD"))
    both = [(d, sgd, usd[d]) for d, sgd in series(fx, "SGD") if usd.get(d)]
    if not both:
        raise SourceError("the ECB returned no day with both a SGD and a USD rate")
    d0, sgd0, usd0 = both[-1]
    l0 = round(sgd0 / usd0, 4)
    d1, l1 = (both[-2][0], round(both[-2][1] / both[-2][2], 4)) if len(both) > 1 else (None, None)
    chg, pct = move(l0, l1)
    return {"key": "usdsgd", "label": "USD/SGD", "level": l0, "chg": chg, "pct": pct,
            "obs_date": d0.isoformat(), "prior_date": d1.isoformat() if d1 else None,
            "as_of": "Worked out from ECB reference rates, {} (EUR/SGD {:.4f} \u00f7 EUR/USD {:.4f})".format(
                day_label(d0), sgd0, usd0),
            "source": "ECB", "url": ECB_ALL_FX_PAGE}


def group_ecb(asof):
    numbers, missing = [], []
    fx = ecb_fx(asof)
    try:
        s = series(fx, "USD")
        d0, l0 = s[-1]
        d1, l1 = s[-2] if len(s) > 1 else (None, None)
        chg, pct = move(l0, l1)
        numbers.append({"key": "eurusd", "label": "EUR/USD", "level": l0, "chg": chg, "pct": pct,
                        "obs_date": d0.isoformat(), "prior_date": d1.isoformat() if d1 else None,
                        "as_of": "ECB reference rate, {}".format(day_label(d0)), "source": "ECB", "url": ECB_FX_PAGE})
    except SourceError as e:
        missing.append({"key": "eurusd", "reason": str(e)})
    try:
        numbers.append(usdsgd_row(fx))
    except SourceError as e:
        missing.append({"key": "usdsgd", "reason": str(e)})
    try:
        start = asof - dt.timedelta(days=3 * 365)
        url = ECB_API + "FM/B.U2.EUR.4F.KR.DFR.LEV?startPeriod={}&endPeriod={}&format=csvdata".format(
            start.isoformat(), asof.isoformat())
        s = parse_ecb(get_ok(url))
        if not s:
            raise SourceError("the ECB returned no deposit rate observations")
        level = s[-1][1]
        i = len(s) - 1
        while i > 0 and s[i - 1][1] == level:  # walk back to the day this level began
            i -= 1
        since = s[i][0]
        if i > 0:
            chg_bp = bp(level, s[i - 1][1], 1)
            as_of = "ECB deposit facility rate, in force since {} ({:+g}bp)".format(
                "{} {} {}".format(since.day, MONTHS[since.month - 1], since.year), chg_bp)
        else:
            chg_bp = None
            as_of = "ECB deposit facility rate, unchanged since at least {} {} {}".format(
                since.day, MONTHS[since.month - 1], since.year)
        # no obs_date: this series has a row only on the days the rate changed, so the level is simply "in force"
        numbers.append({"key": "ecb", "label": "ECB deposit rate", "level": level, "unit": "%", "chg_bp": chg_bp,
                        "in_force_since": since.isoformat(), "as_of": as_of,
                        "source": "ECB", "url": ECB_RATES_PAGE})
    except SourceError as e:
        missing.append({"key": "ecb", "reason": str(e)})
    return numbers, missing


# ---------- Bundesbank ----------
def parse_bund(text):
    """-> [(date, yield)] oldest first; the notes above the figures and days without a value are skipped."""
    out = []
    for r in csv.reader(io.StringIO(text)):
        try:
            out.append((dt.date.fromisoformat(r[0].strip()), float(r[1])))
        except (IndexError, ValueError):
            continue
    out.sort(key=lambda r: r[0])
    return out


def group_bund(asof):
    url = BUND_API + "&startPeriod={}&endPeriod={}".format((asof - dt.timedelta(days=21)).isoformat(), asof.isoformat())
    s = [r for r in parse_bund(get_ok(url)) if r[0] <= asof]
    if not s:
        return [], [{"key": "bund10", "reason": "no Bund 10Y value on or before {}".format(asof.isoformat())}]
    d0, l0 = s[-1]
    d1, l1 = s[-2] if len(s) > 1 else (None, None)
    as_of = "Bundesbank daily yield, {} (set about midday, not a close)".format(day_label(d0))
    if d1:
        as_of += ", vs {:.2f}% on {}".format(l1, day_label(d1))
    return [{"key": "bund10", "label": "Bund 10Y", "level": l0, "unit": "%", "chg_bp": bp(l0, l1),
             "obs_date": d0.isoformat(), "prior_date": d1.isoformat() if d1 else None, "as_of": as_of,
             "source": "Bundesbank", "url": BUND_LINK}], []


# ---------- Japan MOF ----------
def parse_jgb(text, asof, col="10Y"):
    """-> [(date, yield)] newest first, only dates on or before asof; bad or dash rows are skipped."""
    rows = list(csv.reader(io.StringIO(text)))
    idx = None
    out = []
    for r in rows:
        if idx is None:
            if r and r[0].strip() == "Date" and col in r:
                idx = r.index(col)
            continue
        try:
            d = dt.datetime.strptime(r[0].strip(), "%Y/%m/%d").date()
            v = float(r[idx])
        except (ValueError, IndexError):
            continue
        if d <= asof:
            out.append((d, v))
    out.sort(key=lambda r: r[0], reverse=True)
    return out


def group_jgb(asof):
    rows = parse_jgb(get_ok(JGB_URL), asof)
    if len(rows) < 2:  # the first trading day of the month: the prior row is in the history file
        try:
            seen = set(d for d, _ in rows)
            rows += [r for r in parse_jgb(get_ok(JGB_ALL_URL), asof) if r[0] not in seen]
        except SourceError:
            pass
        rows.sort(key=lambda r: r[0], reverse=True)
    if not rows:
        return [], [{"key": "jgb10", "reason": "no JGB 10Y row on or before {}".format(asof.isoformat())}]
    d0, l0 = rows[0]
    d1, l1 = rows[1] if len(rows) > 1 else (None, None)
    as_of = "{} close, MOF benchmark yield".format(day_label(d0))
    if d1:
        as_of += ", vs {:.3f}% on {}".format(l1, day_label(d1))
    return [{"key": "jgb10", "label": "JGB 10Y", "level": l0, "unit": "%", "chg_bp": bp(l0, l1, 1),
             "obs_date": d0.isoformat(), "prior_date": d1.isoformat() if d1 else None, "as_of": as_of,
             "source": "Ministry of Finance Japan", "url": JGB_URL}], []


# ---------- BNM open data ----------
def parse_mgs(text, asof, tenure):
    """-> [(date, close, maturity)] newest first for one MGS benchmark; a day without a trade has no row."""
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("instrument") != "mgs" or row.get("tenure") != tenure:
            continue
        try:
            d, v = dt.date.fromisoformat(row["date"]), float(row["close"])
        except (KeyError, TypeError, ValueError):
            continue
        if d <= asof:
            out.append((d, v, row.get("maturity")))
    out.sort(key=lambda r: r[0], reverse=True)
    return out


def group_mgs(asof):
    text = get_ok(MGS_URL)
    numbers, missing = [], []
    for key, tenure, label in (("mgs3", "3y", "MGS 3Y"), ("mgs5", "5y", "MGS 5Y"), ("mgs10", "10y", "MGS 10Y")):
        s = parse_mgs(text, asof, tenure)
        if not s:
            missing.append({"key": key, "reason": "no {} row on or before {}".format(label, asof.isoformat())})
            continue
        d0, l0, bond0 = s[0]
        d1, l1, bond1 = s[1] if len(s) > 1 else (None, None, None)
        as_of = "{} close".format(short_day(d0))
        if d1 and bond1 != bond0:  # a new benchmark bond: the two yields are not the same paper
            as_of += ", new benchmark bond (the old one closed at {:.2f}% on {})".format(l1, short_day(d1))
            l1 = None
        elif d1:
            as_of += ", vs {:.2f}% on {}".format(l1, short_day(d1))
        numbers.append({"key": key, "label": label, "level": l0, "unit": "%", "chg_bp": bp(l0, l1),
                        "obs_date": d0.isoformat(), "prior_date": d1.isoformat() if d1 else None,
                        "as_of": as_of, "source": "BNM", "url": MGS_URL})
    return numbers, missing


def group_myor(asof):
    s = []
    for row in csv.DictReader(io.StringIO(get_ok(MYOR_URL))):
        if row.get("rate") != "myor":  # "myor_i" is the Islamic rate
            continue
        try:
            d, v = dt.date.fromisoformat(row["date"]), float(row["reference_rate"])
        except (KeyError, TypeError, ValueError):
            continue
        if d <= asof:
            s.append((d, v))
    s.sort(key=lambda r: r[0], reverse=True)
    if not s:
        return [], [{"key": "myor", "reason": "no MYOR row on or before {}".format(asof.isoformat())}]
    d0, l0 = s[0]
    d1, l1 = s[1] if len(s) > 1 else (None, None)
    as_of = short_day(d0)
    if d0 < asof:
        as_of += " (latest published; BNM posts MYOR the next business day)"
    return [{"key": "myor", "label": "MYOR (overnight)", "level": l0, "unit": "%", "chg_bp": bp(l0, l1),
             "obs_date": d0.isoformat(), "prior_date": d1.isoformat() if d1 else None, "as_of": as_of,
             "source": "BNM", "url": MYOR_URL}], []


# ---------- run ----------
RUNNERS = {"bnm": group_bnm, "ust": group_ust, "ecb": group_ecb, "bund": group_bund, "jgb": group_jgb,
           "mgs": group_mgs, "myor": group_myor}
GROUP_KEYS = {"bnm": [c[1] for c in BNM_CURRENCIES] + ["opr"], "ust": ["ust2", "ust10"],
              "ecb": ["eurusd", "usdsgd", "ecb"], "bund": ["bund10"], "jgb": ["jgb10"],
              "mgs": ["mgs3", "mgs5", "mgs10"], "myor": ["myor"]}


def run_group(name, asof):
    try:
        return RUNNERS[name](asof)
    except SourceError as e:
        return [], [{"key": k, "reason": str(e)} for k in GROUP_KEYS[name]]
    except Exception as e:  # a parsing surprise in one group never stops the others
        return [], [{"key": k, "reason": "unexpected error: {}".format(e)} for k in GROUP_KEYS[name]]


def run(groups, asof):
    with ThreadPoolExecutor(max_workers=len(groups)) as pool:
        results = list(pool.map(lambda g: run_group(g, asof), groups))
    out = {"v": 1, "asof": asof.isoformat(), "groups": list(groups), "numbers": [], "missing": []}
    for nums, miss in results:
        out["numbers"].extend(nums)
        out["missing"].extend(miss)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dd_numbers.py", description="Fixed-URL numbers for the Daily Desk writers.")
    ap.add_argument("--asof", help="newest date to use, YYYY-MM-DD (default: today in Malaysia)")
    ap.add_argument("--groups", default=",".join(GROUPS), help="comma list of: " + ", ".join(GROUPS))
    ap.add_argument("--timeout", type=float, default=20, help="seconds per request (default 20)")
    args = ap.parse_args(argv)  # a bad argument exits with code 2
    try:
        asof = (dt.datetime.strptime(args.asof, "%Y-%m-%d").date() if args.asof
                else (dt.datetime.utcnow() + dt.timedelta(hours=8)).date())
    except ValueError:
        print("error: --asof must be YYYY-MM-DD", file=sys.stderr)
        return 2
    groups = [g.strip() for g in args.groups.split(",") if g.strip()]
    bad = [g for g in groups if g not in RUNNERS]
    if bad or not groups:
        print("error: --groups takes any of: {}".format(", ".join(GROUPS)), file=sys.stderr)
        return 2
    _CFG["timeout"] = args.timeout
    print(json.dumps(run(groups, asof), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
