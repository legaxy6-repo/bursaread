import json
import os
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import dd_rules  # noqa: E402

DATE = "2026-12-07"
BURSA = "2026-12-04"
SRC = "https://www.channelnewsasia.com/x"


def row(key, level, chg=None, pct=None, **kw):
    r = {"key": key, "label": key.upper(), "level": level, "chg": chg, "pct": pct, "as_of": "4 Dec",
         "source": "BNM", "url": "https://www.bnm.gov.my/exchange-rates"}
    r.update(kw)
    return r


def base_edition():
    return {"v": 1, "date": DATE, "bursa_date": BURSA, "headline": "A quiet session.",
            "fx": [row("usdmyr", 4.1845, 0.012, 0.29), row("audmyr", 2.7519, -0.0128, -0.46)],
            "rates": [row("mgs10", 3.82, chg_bp=0, unit="%"), row("ust10", 4.00, chg_bp=0, unit="%"),
                      row("spread_bp", -18, unit="bp", source="Desk calc", url=None)],
            "markets": [row("klci", 1582.41, -13.64, -0.85, source="Bernama", url="https://www.malaymail.com/x")],
            "one_thing": {"steps": []}, "sections": [], "calendar": [], "gaps": []}


def base_closes():
    return {"date": BURSA, "usdmyr": 4.1845, "audmyr": 2.7519, "mgs10": 3.82, "ust10": 4.0, "spread_bp": -18,
            "klci": 1582.41, "klci_chg": -13.64, "dxy": None, "fx_basis": dd_rules.FX_BASIS}


class Data:
    """Writes documents into a temp folder the way the ArtifactData export does."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def put(self, coll, doc_id, doc, envelope=False):
        d = os.path.join(self.dir, coll)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, doc_id + ".json"), "w", encoding="utf-8") as f:
            json.dump({"id": doc_id, "data": doc} if envelope else doc, f)

    def run(self, date=DATE, mode="am", bnm=False):
        docs, errors = dd_rules.load_docs(self.dir)
        out = dd_rules.run(docs, date, mode, bnm=bnm, timeout=1)
        out["errors"] = errors + out["errors"]
        return out

    def close(self):
        self.tmp.cleanup()


def flags(out, problem=None, where=None):
    return [f for f in out["flags"] if (problem is None or f["problem"] == problem)
            and (where is None or f["where"] == where)]


class Base(unittest.TestCase):
    def setUp(self):
        self.d = Data()
        self.addCleanup(self.d.close)


class TestLoading(Base):
    def test_envelope_loads_same_as_raw(self):
        ed = base_edition()
        self.d.put("editions", DATE, ed)
        raw, _ = dd_rules.load_docs(self.d.dir)
        d2 = Data()
        self.addCleanup(d2.close)
        d2.put("editions", DATE, ed, envelope=True)
        env, _ = dd_rules.load_docs(d2.dir)
        self.assertEqual(raw["editions"][DATE], env["editions"][DATE])
        self.assertEqual(raw["editions"][DATE], ed)

    def test_unreadable_file_goes_to_errors(self):
        os.makedirs(os.path.join(self.d.dir, "reads"))
        with open(os.path.join(self.d.dir, "reads", "us-2026-12-07.json"), "w") as f:
            f.write("{not json")
        docs, errors = dd_rules.load_docs(self.d.dir)
        self.assertEqual(docs["reads"], {})
        self.assertTrue(errors[0].startswith("load: reads/us-2026-12-07.json: "))

    def test_missing_doc_is_not_found(self):
        self.d.put("editions", DATE, base_edition())
        out = self.d.run()
        by = {x["doc"]: x for x in out["docs"]}
        self.assertTrue(by["editions/" + DATE]["found"])
        self.assertFalse(by["closes/" + BURSA]["found"])
        self.assertFalse(by["reads/us-" + DATE]["found"])
        self.assertEqual(len(out["docs"]), 6)
        self.assertEqual(out["flags"], [])

    def test_output_shape(self):
        self.d.put("editions", DATE, base_edition())
        out = self.d.run()
        self.assertEqual(list(out), ["v", "date", "mode", "docs", "flags", "candidates", "verified",
                                     "unverifiable", "rules_run", "errors"])
        self.assertEqual(out["rules_run"], ["math", "closes", "owner", "spread", "gaps", "domains", "format",
                                            "calendar", "advice"])  # bnm off
        self.assertEqual(out["docs"][0], {"doc": "editions/" + DATE, "part": "main", "found": True,
                                          "items": 6})

    def test_us_mode_selects_only_us_open(self):
        self.d.put("reads", "us-" + DATE, {"area": "us", "date": DATE, "numbers": [row("sp500", 1)],
                                           "us_open": {"board": [row("sp500", None, None, 0.5)], "drivers": [
                                               {"text": "x", "kind": "inference"}]}})
        out = self.d.run(mode="us")
        self.assertEqual(out["docs"], [{"doc": "reads/us-" + DATE, "part": "us_open", "found": True, "items": 2}])


class TestMath(Base):
    def test_pct_ok_and_wrong(self):
        ed = base_edition()
        self.d.put("editions", DATE, ed)
        self.assertEqual(flags(self.d.run(), "math"), [])
        ed["fx"][0]["pct"] = 0.40
        self.d.put("editions", DATE, ed)
        f = flags(self.d.run(), "math")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["where"], f[0]["key"], f[0]["severity"]), ("fx[0]", "usdmyr", "error"))
        self.assertIn("pct is 0.4 but chg/(level-chg) gives 0.29", f[0]["detail"])

    def test_one_decimal_pct_is_allowed_its_rounding(self):
        ed = base_edition()
        r = ed["fx"][0]
        for level, chg, pct, wrong in ((93.9, 3.29, 3.6, 0), (84.34, 2.67, 3.3, 0), (93.9, 3.29, 3.5, 1), (93.9, 3.29, 3.66, 1)):
            r.update(level=level, chg=chg, pct=pct)
            self.d.put("editions", DATE, ed)
            self.assertEqual(len(flags(self.d.run(), "math")), wrong, (level, pct))

    def test_spread_wrong(self):
        ed = base_edition()
        ed["rates"][2]["level"] = 400
        self.d.put("editions", DATE, ed)
        f = flags(self.d.run(), "math")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["where"], "rates[2]")
        self.assertIn("-18", f[0]["detail"])

    def test_closes_spread_wrong(self):
        c = base_closes()
        c["spread_bp"] = 400
        self.d.put("editions", DATE, base_edition())
        self.d.put("closes", BURSA, c)
        f = flags(self.d.run(), "math")
        self.assertEqual([x["where"] for x in f], ["closes.spread_bp"])

    def test_chg_bp_is_only_a_candidate(self):
        ed = base_edition()
        ed["rates"][0]["chg_bp"] = 9
        self.d.put("editions", DATE, ed)
        self.d.put("closes", "2026-12-03", {"date": "2026-12-03", "mgs10": 3.80, "fx_basis": dd_rules.FX_BASIS})
        self.d.put("closes", "2026-12-04", base_closes())  # the bursa_date row is not "before" it
        out = self.d.run()
        self.assertEqual(flags(out), [])
        c = [x for x in out["candidates"] if x["rule"] == "chg_bp"]
        self.assertEqual(len(c), 1)
        self.assertEqual(c[0]["why"], "chg_bp 9 vs 2 from the 2026-12-03 close")

    def test_bool_is_not_numeric(self):
        ed = base_edition()
        ed["fx"][0].update(level=True, chg=1, pct=500)
        self.d.put("editions", DATE, ed)
        self.assertEqual(flags(self.d.run(), "math"), [])


class TestCloses(Base):
    def test_matching_closes_is_clean(self):
        self.d.put("editions", DATE, base_edition())
        self.d.put("closes", BURSA, base_closes())
        self.assertEqual(self.d.run()["flags"], [])

    def test_usdmyr_mismatch(self):
        c = base_closes()
        c["usdmyr"] = 4.1160
        self.d.put("editions", DATE, base_edition())
        self.d.put("closes", BURSA, c)
        f = flags(self.d.run(), "closes_mismatch")
        self.assertEqual([x["where"] for x in f], ["closes.usdmyr"])
        self.assertEqual(f[0]["detail"], "History row has 4.116; the edition has 4.1845")
        self.assertEqual((f[0]["doc"], f[0]["severity"]), ("closes/" + BURSA, "error"))

    def test_wrong_fx_basis(self):
        c = base_closes()
        c["fx_basis"] = "Bernama 6pm close"
        self.d.put("editions", DATE, base_edition())
        self.d.put("closes", BURSA, c)
        self.assertEqual([x["where"] for x in flags(self.d.run(), "closes_mismatch")], ["closes.fx_basis"])

    def test_no_edition_figure_and_null_never_flagged(self):
        c = base_closes()
        c["gold"] = 3795.1   # the edition has no gold row
        c["dxy"] = None
        self.d.put("editions", DATE, base_edition())
        self.d.put("closes", BURSA, c)
        f = flags(self.d.run(), "closes_mismatch")
        self.assertEqual([x["where"] for x in f], ["closes.gold"])
        self.assertEqual(f[0]["detail"], "History row has 3795.1; the edition has no figure")

    def test_klci_chg(self):
        c = base_closes()
        c["klci_chg"] = -12.0
        self.d.put("editions", DATE, base_edition())
        self.d.put("closes", BURSA, c)
        self.assertEqual([x["where"] for x in flags(self.d.run(), "closes_mismatch")], ["closes.klci_chg"])


def read(area, **kw):
    d = {"v": 1, "area": area, "date": DATE, "headline": "A day.", "points": [], "numbers": [],
         "developments": [], "calendar": [], "gaps": []}
    d.update(kw)
    return d


def point(text="A line.", source="Reuters (via CNA)", kind="reported", url=SRC):
    return {"text": text, "source": source, "kind": kind, "url": url}


def cands(out, rule):
    return [c for c in out["candidates"] if c["rule"] == rule]


class TestOwner(Base):
    def test_global_copy_with_different_pct_is_an_error(self):
        self.d.put("editions", DATE, base_edition())
        self.d.put("reads", "us-" + DATE, read("us", numbers=[row("sp500", 7297.07, None, -1.47)]))
        self.d.put("reads", "gl-" + DATE, read("gl", numbers=[row("sp500", 7297.07, None, -1.40)]))
        f = flags(self.d.run(), "owner_mismatch")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["doc"], f[0]["where"], f[0]["severity"]), ("reads/gl-" + DATE, "numbers[0]", "error"))
        self.assertEqual(f[0]["detail"], "pct -1.4 here, -1.47 in reads/us-" + DATE)

    def test_identical_copy_is_clean(self):
        self.d.put("reads", "us-" + DATE, read("us", numbers=[row("sp500", 7297.07, None, -1.47)]))
        self.d.put("reads", "gl-" + DATE, read("gl", numbers=[row("sp500", 7297.07, None, -1.47)]))
        self.assertEqual(flags(self.d.run(), "owner_mismatch"), [])

    def test_global_brent_differs_is_a_warning(self):
        ed = base_edition()
        ed["markets"].append(row("brent", 91.63, -1.3, -1.4))
        self.d.put("editions", DATE, ed)
        self.d.put("reads", "gl-" + DATE, read("gl", numbers=[row("brent", 92.0, -1.3, -1.4)]))
        f = flags(self.d.run(), "owner_mismatch")
        self.assertEqual([(x["severity"], x["key"]) for x in f], [("warning", "brent")])

    def test_edition_copy_of_us_number_is_an_error_and_missing_owner_is_skipped(self):
        ed = base_edition()
        ed["markets"].append(row("sp500", 7297.07, None, -1.47))
        self.d.put("editions", DATE, ed)
        self.assertEqual(flags(self.d.run(), "owner_mismatch"), [])       # no US read to compare with
        self.d.put("reads", "us-" + DATE, read("us", numbers=[row("sp500", 7297.07, None, -1.0)]))
        f = flags(self.d.run(), "owner_mismatch")
        self.assertEqual([(x["doc"], x["severity"]) for x in f], [("editions/" + DATE, "error")])


class TestSpread(Base):
    def put_points(self, sources):
        self.d.put("reads", "us-" + DATE, read("us", points=[point(source=s) for s in sources]))

    def test_three_of_five_from_one_outlet(self):
        self.put_points(["Reuters (via CNA)", "reuters (via The Star)", "AP", "Reuters", "CNA"])
        f = flags(self.d.run(), "source_spread")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["where"], f[0]["severity"], f[0]["item"]), ("read", "warning",
                                                                          "Reuters: 3 of 5 reported lines"))

    def test_five_lines_from_different_outlets(self):
        self.put_points(["Reuters (via CNA)", "AP (via The Star)", "Bloomberg (via The Business Times)", "CNA",
                         "Reuters (via The Straits Times)"])
        self.assertEqual(flags(self.d.run(), "source_spread"), [])

    def test_fewer_than_four_lines_never_flagged(self):
        self.put_points(["CNA", "CNA", "CNA"])
        self.assertEqual(flags(self.d.run(), "source_spread"), [])


class TestGaps(Base):
    def test_gap_wording(self):
        self.d.put("reads", "us-" + DATE, read("us", gaps=["WebFetch blocked on cnbc.com",
                                                          "Singapore index close not confirmed"]))
        f = flags(self.d.run(), "gap_wording")
        self.assertEqual([(x["where"], x["severity"]) for x in f], [("gaps[0]", "warning")])


class TestDomains(Base):
    def test_banned_allowed_and_unknown(self):
        pts = [point(url="https://finance.yahoo.com/quote/X"), point(url="https://www.channelnewsasia.com/x"),
               point(url="https://example.org/x"), point(url="https://notyahoo.com/x")]
        self.d.put("reads", "us-" + DATE, read("us", points=pts))
        out = self.d.run()
        f = flags(out, "source_not_allowed")
        self.assertEqual([(x["where"], x["severity"], x["checked_url"]) for x in f],
                         [("points[0]", "error", "https://finance.yahoo.com/quote/X")])
        self.assertEqual(sorted(c["where"] for c in cands(out, "domain")), ["points[2]", "points[3]"])
        self.assertEqual(cands(out, "domain")[0]["why"], "not on the allowed list; flag only if it isn't a primary source")

    def test_row_urls_are_checked_and_carry_the_key(self):
        ed = base_edition()
        ed["markets"][0]["url"] = "https://www.investing.com/indices/klci"
        self.d.put("editions", DATE, ed)
        f = flags(self.d.run(), "source_not_allowed")
        self.assertEqual([(x["where"], x["key"]) for x in f], [("markets[0]", "klci")])


class TestFormat(Base):
    def test_inference_with_url_is_mislabelled(self):
        pts = [point(kind="inference", source="Desk inference", url=None),
               point(kind="inference", source="Desk inference", url=SRC),
               point(kind="inference", source="Reuters", url=None)]
        self.d.put("reads", "us-" + DATE, read("us", points=pts))
        f = flags(self.d.run(), "inference_mislabelled")
        self.assertEqual([(x["where"], x["severity"]) for x in f], [("points[1]", "warning"), ("points[2]", "warning")])

    def test_link_and_row_candidates(self):
        pts = [point(url="http://www.channelnewsasia.com/x"), point(url=None)]
        nums = [row("sp500", 1.0, 0.1, 10.0, source="Alpha Vantage", url=None),
                row("nasdaq", 1.0, source="Someone", url=None),
                row("dow", 1.0, source="Desk calc", url=None),
                row("wti", None, source="", url=None)]
        self.d.put("reads", "us-" + DATE, read("us", points=pts, numbers=nums))
        out = self.d.run()
        got = sorted((c["where"], c["why"]) for c in cands(out, "format"))
        self.assertEqual(got, [("numbers[1]", "number has no link"), ("points[0]", "link is not https"),
                               ("points[1]", "reported line has no link")])
        self.assertEqual([(u["where"], u["reason"]) for u in out["unverifiable"]],
                         [("numbers[0]", "live data feed, no page to check")])


class TestCalendar(Base):
    def cal(self, date, time_myt):
        d = Data()
        self.addCleanup(d.close)
        d.put("reads", "us-" + date, read("us", date=date, calendar=[{"time_myt": time_myt, "event": "E"}]))
        return d.run(date=date)

    def test_right_weekday(self):
        out = self.cal("2026-12-07", "Mon 7 Dec, 10:00")
        self.assertEqual((flags(out, "calendar"), cands(out, "calendar")), ([], []))

    def test_wrong_weekday(self):
        f = flags(self.cal("2026-12-07", "Tue 7 Dec, 10:00"), "calendar")
        self.assertEqual([(x["where"], x["severity"], x["detail"]) for x in f],
                         [("calendar[0]", "warning", "7 Dec 2026 is a Monday")])

    def test_year_rollover(self):
        out = self.cal("2026-12-30", "Fri 8 Jan")
        self.assertEqual((flags(out, "calendar"), cands(out, "calendar")), ([], []))

    def test_odd_form_is_a_candidate(self):
        out = self.cal("2026-12-07", "7 Dec 10am")
        self.assertEqual(flags(out, "calendar"), [])
        self.assertEqual([c["why"] for c in cands(out, "calendar")], ["time_myt isn't in 'Ddd D Mon, HH:MM' form"])

    def test_time_not_stated_is_still_weekday_checked(self):
        out = self.cal("2026-12-07", "Mon 7 Dec, time not stated")
        self.assertEqual((flags(out, "calendar"), cands(out, "calendar")), ([], []))
        self.assertEqual(len(flags(self.cal("2026-12-07", "Wed 7 Dec, time not stated"), "calendar")), 1)

    def test_us_open_watch_is_checked(self):
        self.d.put("reads", "us-" + DATE, read("us", us_open={"watch": [{"time_myt": "Tue 7 Dec, 23:00",
                                                                       "event": "E"}]}))
        f = flags(self.d.run(mode="us"), "calendar")
        self.assertEqual([x["where"] for x in f], ["us_open.watch[0]"])


class TestAdvice(Base):
    def test_advice_candidate(self):
        ed = base_edition()
        ed["desk"] = {"question": "q", "explain": "Customers should buy gold now.", "check": []}
        self.d.put("editions", DATE, ed)
        out = self.d.run()
        c = cands(out, "advice")
        self.assertEqual([(x["where"], x["why"]) for x in c], [("desk.explain", "may read as advice")])
        self.assertEqual(flags(out), [])

    def test_text_items_and_clean_text(self):
        self.d.put("reads", "us-" + DATE, read("us", points=[point("Analysts set a price target of 5."),
                                                            point("Stocks fell."),
                                                            point("Strategists consider it a bargain.")]))
        self.assertEqual([c["where"] for c in cands(self.d.run(), "advice")], ["points[0]"])


API = "https://api.bnm.gov.my/public/exchange-rate/{}/date/{}?session=1700&quote=rm"


def bnm_body(rate, date, unit=1, code="USD"):
    return {"data": {"currency_code": code, "unit": unit, "rate": {"date": date, "middle_rate": rate}}}


class FakeBnm:
    """Stands in for dd_rules.fetch_json: canned bodies by url, None (an HTTP 404) for anything else."""

    def __init__(self, bodies, raises=None):
        self.bodies, self.raises, self.calls = bodies, raises, []

    def __call__(self, url, timeout):
        self.calls.append(url)
        if self.raises:
            raise self.raises
        return self.bodies.get(url)


class TestBnm(Base):
    def run_bnm(self, bodies, raises=None):
        fake = FakeBnm(bodies, raises)
        with mock.patch.object(dd_rules, "fetch_json", fake):
            out = self.d.run(bnm=True)
        return out, fake

    def usd(self, m0=4.1845, prev=4.1725):
        b = {API.format("USD", "2026-12-04"): bnm_body(m0, "2026-12-04")}
        if prev is not None:
            b[API.format("USD", "2026-12-01")] = bnm_body(prev, "2026-12-01")
        return b

    def test_previous_rate_is_found_on_the_fourth_day_back(self):
        self.d.put("editions", DATE, base_edition())
        out, fake = self.run_bnm(self.usd())
        self.assertEqual(out["flags"], [])
        self.assertEqual(out["errors"], [])
        self.assertEqual(out["verified"], [{"doc": "editions/" + DATE, "part": "main", "where": "fx[0]",
                                            "key": "usdmyr", "source": "BNM API"}])
        usd_days = [u.split("/date/")[1][:10] for u in fake.calls if "/USD/" in u]
        self.assertEqual(usd_days, ["2026-12-04", "2026-12-03", "2026-12-02", "2026-12-01"])
        self.assertIn("bnm", out["rules_run"])

    def test_look_back_stops_after_seven_days(self):
        self.d.put("editions", DATE, base_edition())
        out, fake = self.run_bnm(self.usd(prev=None))
        usd_days = [u.split("/date/")[1][:10] for u in fake.calls if "/USD/" in u]
        self.assertEqual(usd_days, ["2026-12-04"] + ["2026-12-0%d" % d for d in (3, 2, 1)] +
                         ["2026-11-30", "2026-11-29", "2026-11-28", "2026-11-27"])
        self.assertEqual(out["flags"], [])  # no previous rate: the level is checked, the change is not
        self.assertEqual(len(out["verified"]), 1)

    def test_jpy_unit_100_is_used_as_is_and_other_units_are_converted(self):
        ed = base_edition()
        ed["fx"].append(row("jpymyr100", 2.5976, 0.0, 0.0))
        self.d.put("editions", DATE, ed)
        jpy = {API.format("JPY", "2026-12-04"): bnm_body(2.5976, "2026-12-04", unit=100, code="JPY"),
               API.format("JPY", "2026-12-03"): bnm_body(2.5976, "2026-12-03", unit=100, code="JPY")}
        out, _ = self.run_bnm(jpy)
        self.assertEqual([v["key"] for v in out["verified"]], ["jpymyr100"])
        self.assertEqual(out["flags"], [])
        per_unit = {API.format("JPY", "2026-12-04"): bnm_body(0.025976, "2026-12-04", unit=1, code="JPY"),
                    API.format("JPY", "2026-12-03"): bnm_body(0.025976, "2026-12-03", unit=1, code="JPY")}
        out, _ = self.run_bnm(per_unit)
        self.assertEqual([v["key"] for v in out["verified"]], ["jpymyr100"])

    def test_level_off_by_0_0002_is_flagged(self):
        self.d.put("editions", DATE, base_edition())
        out, _ = self.run_bnm(self.usd(m0=4.1847, prev=4.1727))
        f = flags(out, "number_differs")
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["where"], f[0]["key"], f[0]["severity"]), ("fx[0]", "usdmyr", "error"))
        self.assertEqual(f[0]["detail"], "BNM 5pm middle for 2026-12-04 is 4.1847; the read says 4.1845")
        self.assertEqual(f[0]["checked_url"], API.format("USD", "2026-12-04"))
        self.assertEqual(out["verified"], [])

    def test_change_differs(self):
        self.d.put("editions", DATE, base_edition())
        out, _ = self.run_bnm(self.usd(prev=4.1800))
        f = flags(out, "number_differs")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["detail"], "BNM change vs 2026-12-01 is +0.0045; the read says 0.012")

    def test_a_dated_other_than_asked_is_ignored(self):
        self.d.put("editions", DATE, base_edition())
        out, _ = self.run_bnm({API.format("USD", "2026-12-04"): bnm_body(4.1845, "2026-12-03")})
        self.assertEqual((out["flags"], out["verified"], out["errors"]), ([], [], []))

    def test_timeout_is_an_error_not_a_flag(self):
        self.d.put("editions", DATE, base_edition())
        out, _ = self.run_bnm({}, raises=TimeoutError("timed out"))
        self.assertEqual(out["flags"], [])
        self.assertEqual(out["verified"], [])
        self.assertIn("bnm: USD 2026-12-04: timed out", out["errors"])

    def test_one_failing_rule_does_not_stop_the_others(self):
        self.d.put("editions", DATE, base_edition())
        with mock.patch.object(dd_rules, "rule_math", side_effect=ValueError("boom")):
            with mock.patch.object(dd_rules, "RULES", [("math", dd_rules.rule_math)] + dd_rules.RULES[1:]):
                out = self.d.run()
        self.assertIn("math: boom", out["errors"])
        self.assertIn("advice", out["rules_run"])

    def test_closes_fields_are_checked(self):
        c = base_closes()
        c["audmyr"] = 2.7000
        self.d.put("editions", DATE, base_edition())
        self.d.put("closes", BURSA, c)
        bodies = self.usd()
        bodies[API.format("AUD", "2026-12-04")] = bnm_body(2.7519, "2026-12-04", code="AUD")
        bodies[API.format("AUD", "2026-12-03")] = bnm_body(2.7647, "2026-12-03", code="AUD")
        out, _ = self.run_bnm(bodies)
        self.assertEqual([(f["doc"], f["where"]) for f in flags(out, "number_differs")],
                         [("closes/" + BURSA, "closes.audmyr")])
        self.assertNotIn("key", flags(out, "number_differs")[0])
        ok = sorted((v["doc"], v["where"]) for v in out["verified"])
        self.assertEqual(ok, [("closes/" + BURSA, "closes.usdmyr"), ("editions/" + DATE, "fx[0]"),
                              ("editions/" + DATE, "fx[1]")])

    def test_opr(self):
        ed = base_edition()
        ed["rates"].insert(0, row("opr", 2.75, chg_bp=0, unit="%"))
        self.d.put("editions", DATE, ed)
        opr = {"https://api.bnm.gov.my/public/opr": {"data": {"new_opr_level": 2.75, "date": "2026-11-05"}}}
        out, _ = self.run_bnm(opr)
        self.assertEqual(out["flags"], [])
        self.assertEqual([v["key"] for v in out["verified"]], ["opr"])
        opr["https://api.bnm.gov.my/public/opr"]["data"]["new_opr_level"] = 3.0
        out, _ = self.run_bnm(opr)
        self.assertEqual([f["detail"] for f in flags(out, "number_differs")],
                         ["BNM's OPR is 3.0; the read says 2.75"])

    def test_us_mode_never_calls_the_api(self):
        self.d.put("reads", "us-" + DATE, read("us", us_open={"board": []}))
        fake = FakeBnm({})
        with mock.patch.object(dd_rules, "fetch_json", fake):
            self.d.run(mode="us", bnm=True)
        self.assertEqual(fake.calls, [])


class TestFetchJson(unittest.TestCase):
    class Resp:
        def __init__(self, body):
            self.body = body

        def read(self):
            return self.body.encode()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def http_error(self, code):
        return urllib.error.HTTPError("u", code, "x", {}, None)

    def test_ok_sends_the_headers(self):
        with mock.patch("urllib.request.urlopen", return_value=self.Resp('{"data": {"a": 1}}')) as m:
            self.assertEqual(dd_rules.fetch_json("https://api.bnm.gov.my/public/opr", 7), {"data": {"a": 1}})
        req = m.call_args[0][0]
        self.assertEqual(req.get_header("Accept"), "application/vnd.BNM.API.v1+json")
        self.assertEqual(req.get_header("User-agent"), "curl/8.5.0")
        self.assertEqual(m.call_args[1]["timeout"], 7)

    def test_404_and_no_data_give_none(self):
        with mock.patch("urllib.request.urlopen", side_effect=self.http_error(404)):
            self.assertIsNone(dd_rules.fetch_json("https://example.test/x", 1))
        with mock.patch("urllib.request.urlopen", return_value=self.Resp('{"message": "No records found."}')):
            self.assertIsNone(dd_rules.fetch_json("https://example.test/x", 1))

    def test_other_errors_raise(self):
        with mock.patch("urllib.request.urlopen", side_effect=self.http_error(500)):
            with self.assertRaises(urllib.error.HTTPError):
                dd_rules.fetch_json("https://example.test/x", 1)
        with mock.patch("urllib.request.urlopen", side_effect=TimeoutError("t")):
            with self.assertRaises(TimeoutError):
                dd_rules.fetch_json("https://example.test/x", 1)


if __name__ == "__main__":
    unittest.main()
