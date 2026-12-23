import contextlib
import datetime as dt
import io
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import dd_numbers as n  # noqa: E402

UST_CSV = """Date,"1 Mo","2 Yr","10 Yr"
12/17/2026,4.30,4.81,4.99
12/16/2026,4.30,4.71,4.90
12/15/2026,4.31,4.67,4.88
12/18/2026,4.30,4.90,5.00
"""
ECB_FX = """KEY,FREQ,CURRENCY,TIME_PERIOD,OBS_VALUE
EXR.D.USD.EUR.SP00.A,D,USD,2026-12-16,1.0704
EXR.D.USD.EUR.SP00.A,D,USD,2026-12-17,1.0711
"""
ECB_FX_SGD = """KEY,FREQ,CURRENCY,TIME_PERIOD,OBS_VALUE
EXR.D.SGD.EUR.SP00.A,D,SGD,2026-12-16,1.3920
EXR.D.SGD.EUR.SP00.A,D,SGD,2026-12-17,1.3950
"""
ECB_FILE = """<?xml version="1.0" encoding="UTF-8"?><g:Envelope xmlns:g="http://www.gesmes.org/xml/2002-08-01"
 xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref"><Cube>
<Cube time="2026-12-18"><Cube currency="USD" rate="1.0800"/><Cube currency="SGD" rate="1.4000"/></Cube>
<Cube time="2026-12-17"><Cube currency="USD" rate="1.0711"/><Cube currency="JPY" rate="172.8"/><Cube currency="SGD" rate="1.3950"/></Cube>
<Cube time="2026-12-16"><Cube currency="USD" rate="1.0704"/><Cube currency="SGD" rate="1.3920"/></Cube>
</Cube></g:Envelope>"""
BUND_CSV = """\ufeff"",BBSSY.D.REN.EUR.A630.000000WT1010.A,BBSSY.D.REN.EUR.A630.000000WT1010.A_FLAGS
"",Daily yield of the current 10 year federal bond,
Decimals,2,
last update,2026-12-22 13:57:56,
2026-12-18,3.18,
2026-12-19,.,No value available
2026-12-20,.,No value available
2026-12-21,3.20,
2026-12-22,3.23,
"""
ECB_DFR = """KEY,TIME_PERIOD,OBS_VALUE
FM.B.U2.EUR.4F.KR.DFR.LEV,2026-06-10,2.25
FM.B.U2.EUR.4F.KR.DFR.LEV,2026-09-16,2.50
FM.B.U2.EUR.4F.KR.DFR.LEV,2026-09-17,2.50
FM.B.U2.EUR.4F.KR.DFR.LEV,2026-12-17,2.50
"""
JGB_CSV = """Interest Rate (2026) (Percent per annum)
Date,1Y,2Y,10Y,20Y
2026/12/16,0.9,1.1,2.614,3.1
2026/12/17,0.9,1.2,2.701,3.2
2026/12/18,-,-,-,-
junk line
"""


def bnm_body(code, date, mid, unit=1):
    return json.dumps({"data": {"currency_code": code, "unit": unit,
                                "rate": {"date": date, "buying_rate": None, "selling_rate": None, "middle_rate": mid}}})


class Fake:
    """Stands in for dd_numbers.http_get: maps a url fragment to (status, text) or an exception."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def __call__(self, url, accept=None):
        self.calls.append(url)
        for frag, resp in self.routes:
            if frag in url:
                if isinstance(resp, Exception):
                    raise resp
                if callable(resp):
                    return resp(url)
                return resp
        return 404, ""


class Patched(unittest.TestCase):
    def use(self, routes):
        self.fake = Fake(routes)
        orig = n.http_get
        n.http_get = self.fake
        self.addCleanup(setattr, n, "http_get", orig)


class Helpers(unittest.TestCase):
    def test_day_label(self):
        self.assertEqual(n.day_label(dt.date(2026, 12, 17)), "Thu 17 Dec")

    def test_bp_is_integer_when_whole(self):
        self.assertEqual(n.bp(4.81, 4.71), 10)
        self.assertIsInstance(n.bp(4.81, 4.71), int)
        self.assertEqual(n.bp(2.701, 2.614, 1), 8.7)
        self.assertIsNone(n.bp(4.81, None))

    def test_move(self):
        self.assertEqual(n.move(4.5, 4.4), (0.1, 2.27))
        self.assertEqual(n.move(4.5, None), (None, None))


class UstTests(Patched):
    def test_levels_changes_and_dates(self):
        self.use([("daily-treasury-rates.csv/2026", (200, UST_CSV))])
        nums, miss = n.group_ust(dt.date(2026, 12, 17))
        self.assertEqual(miss, [])
        t2 = {r["key"]: r for r in nums}["ust2"]
        self.assertEqual((t2["level"], t2["chg_bp"], t2["obs_date"], t2["prior_date"]),
                         (4.81, 10, "2026-12-17", "2026-12-16"))
        self.assertEqual(t2["as_of"], "Thu 17 Dec par yield curve, vs 4.71% on Wed 16 Dec")
        self.assertTrue(t2["url"].endswith("field_tdr_date_value_month=202612"))

    def test_rows_after_asof_are_ignored(self):
        self.use([("daily-treasury-rates.csv/2026", (200, UST_CSV))])
        nums, _ = n.group_ust(dt.date(2026, 12, 16))
        t10 = {r["key"]: r for r in nums}["ust10"]
        self.assertEqual((t10["level"], t10["obs_date"], t10["chg_bp"]), (4.90, "2026-12-16", 2))

    def test_new_year_reads_the_prior_years_file(self):
        jan = "Date,\"2 Yr\",\"10 Yr\"\n01/04/2027,4.50,4.60\n"
        dec = "Date,\"2 Yr\",\"10 Yr\"\n12/31/2026,4.40,4.55\n"
        self.use([("daily-treasury-rates.csv/2027", (200, jan)), ("daily-treasury-rates.csv/2026", (200, dec))])
        nums, _ = n.group_ust(dt.date(2027, 1, 4))
        t2 = {r["key"]: r for r in nums}["ust2"]
        self.assertEqual((t2["chg_bp"], t2["prior_date"]), (10, "2026-12-31"))

    def test_http_error_is_a_missing_row_not_a_crash(self):
        self.use([("treasury.gov", (503, ""))])
        nums, miss = n.run_group("ust", dt.date(2026, 12, 17))
        self.assertEqual(nums, [])
        self.assertEqual([m["key"] for m in miss], ["ust2", "ust10"])
        self.assertIn("503", miss[0]["reason"])


class EcbTests(Patched):
    def test_eurusd_and_deposit_rate(self):
        self.use([("EXR/D.USD.EUR", (200, ECB_FX)), ("EXR/D.SGD.EUR", (200, ECB_FX_SGD)), ("FM/B.U2", (200, ECB_DFR))])
        nums, miss = n.group_ecb(dt.date(2026, 12, 17))
        self.assertEqual(miss, [])
        by = {r["key"]: r for r in nums}
        self.assertEqual((by["eurusd"]["level"], by["eurusd"]["chg"], by["eurusd"]["pct"]), (1.0711, 0.0007, 0.07))
        self.assertEqual(by["ecb"]["level"], 2.5)
        self.assertEqual(by["ecb"]["in_force_since"], "2026-09-16")
        self.assertNotIn("obs_date", by["ecb"])  # the series only has rows on change dates
        self.assertEqual(by["ecb"]["chg_bp"], 25)
        self.assertIn("in force since 16 Sep 2026 (+25bp)", by["ecb"]["as_of"])

    def test_unchanged_for_the_whole_window(self):
        flat = "KEY,TIME_PERIOD,OBS_VALUE\nX,2024-01-01,2.5\nX,2026-12-17,2.5\n"
        self.use([("EXR/D.USD.EUR", (200, ECB_FX)), ("EXR/D.SGD.EUR", (200, ECB_FX_SGD)), ("FM/B.U2", (200, flat))])
        nums, _ = n.group_ecb(dt.date(2026, 12, 17))
        e = {r["key"]: r for r in nums}["ecb"]
        self.assertIsNone(e["chg_bp"])
        self.assertIn("unchanged since at least 1 Jan 2024", e["as_of"])

    def test_one_series_failing_keeps_the_other(self):
        self.use([("EXR/D.USD.EUR", (200, ECB_FX)), ("EXR/D.SGD.EUR", (200, ECB_FX_SGD)), ("FM/B.U2", (500, ""))])
        nums, miss = n.group_ecb(dt.date(2026, 12, 17))
        self.assertEqual([r["key"] for r in nums], ["eurusd", "usdsgd"])
        self.assertEqual([m["key"] for m in miss], ["ecb"])


    def test_usdsgd_is_the_cross_of_two_ecb_rates(self):
        self.use([("eurofxref-hist-90d", (200, ECB_FILE)), ("FM/B.U2", (200, ECB_DFR))])
        nums, miss = n.group_ecb(dt.date(2026, 12, 17))
        self.assertEqual(miss, [])
        by = {r["key"]: r for r in nums}
        r = by["usdsgd"]
        self.assertEqual((r["level"], r["chg"]), (round(1.3950 / 1.0711, 4), round(round(1.3950 / 1.0711, 4) - round(1.3920 / 1.0704, 4), 4)))
        self.assertEqual((r["obs_date"], r["prior_date"]), ("2026-12-17", "2026-12-16"))
        self.assertIn("EUR/SGD 1.3950 \u00f7 EUR/USD 1.0711", r["as_of"])
        self.assertEqual((by["eurusd"]["level"], by["eurusd"]["chg"]), (1.0711, 0.0007))
        self.assertFalse(any("EXR/" in u for u in self.fake.calls))  # the file was enough

    def test_ecb_file_down_or_broken_falls_back_to_the_api(self):
        for resp in (n.SourceError("network error: down"), (200, "<html><p>")):
            self.use([("eurofxref-hist-90d", resp), ("EXR/D.USD.EUR", (200, ECB_FX)), ("EXR/D.SGD.EUR", (200, ECB_FX_SGD)),
                      ("FM/B.U2", (200, ECB_DFR))])
            nums, miss = n.group_ecb(dt.date(2026, 12, 17))
            self.assertEqual(([r["key"] for r in nums], miss), (["eurusd", "usdsgd", "ecb"], []))

    def test_no_sgd_rate_leaves_only_usdsgd_missing(self):
        self.use([("EXR/D.USD.EUR", (200, ECB_FX)), ("FM/B.U2", (200, ECB_DFR))])
        nums, miss = n.group_ecb(dt.date(2026, 12, 17))
        self.assertEqual([r["key"] for r in nums], ["eurusd", "ecb"])
        self.assertEqual([m["key"] for m in miss], ["usdsgd"])


class BundTests(Patched):
    def test_latest_yield_skips_days_without_a_value(self):
        self.use([("bundesbank.de", (200, BUND_CSV))])
        r = n.group_bund(dt.date(2026, 12, 21))[0][0]
        self.assertEqual((r["key"], r["level"], r["chg_bp"]), ("bund10", 3.2, 2))
        self.assertEqual((r["obs_date"], r["prior_date"]), ("2026-12-21", "2026-12-18"))
        self.assertIn("Mon 21 Dec (set about midday, not a close), vs 3.18% on Fri 18 Dec", r["as_of"])

    def test_no_value_or_blocked_is_missing(self):
        self.use([("bundesbank.de", (200, "nothing here"))])
        self.assertEqual(n.group_bund(dt.date(2026, 12, 21))[1][0]["key"], "bund10")
        self.use([("bundesbank.de", (403, ""))])
        self.assertEqual([m["key"] for m in n.run(["bund"], dt.date(2026, 12, 21))["missing"]], ["bund10"])


class JgbTests(Patched):
    def test_latest_row_and_change(self):
        self.use([("jgbcme.csv", (200, JGB_CSV))])
        nums, miss = n.group_jgb(dt.date(2026, 12, 18))
        self.assertEqual(miss, [])
        r = nums[0]
        self.assertEqual((r["level"], r["chg_bp"], r["obs_date"], r["prior_date"]),
                         (2.701, 8.7, "2026-12-17", "2026-12-16"))
        self.assertEqual(r["source"], "Ministry of Finance Japan")

    def test_dash_and_junk_rows_are_skipped(self):
        rows = n.parse_jgb(JGB_CSV, dt.date(2026, 12, 31))
        self.assertEqual([d.isoformat() for d, _ in rows], ["2026-12-17", "2026-12-16"])

    def test_first_day_of_month_falls_back_to_history(self):
        cur = "Date,1Y,10Y\n2027/01/04,0.9,2.80\n"
        hist = "Date,1Y,10Y\n2026/12/30,0.9,2.70\n6/11/26,0,0\n"
        self.use([("historical/jgbcme_all.csv", (200, hist)), ("jgbcme.csv", (200, cur))])
        nums, _ = n.group_jgb(dt.date(2027, 1, 4))
        self.assertEqual((nums[0]["chg_bp"], nums[0]["prior_date"]), (10, "2026-12-30"))


class BnmTests(Patched):
    RATES = {  # code -> {date: middle}
        "USD": {"2026-12-16": 4.1000, "2026-12-17": 4.1250},
        "SGD": {"2026-12-16": 3.1000, "2026-12-17": 3.1100},
        "CNY": {"2026-12-16": 0.5700, "2026-12-17": 0.5710},
        "AUD": {"2026-12-16": 2.7000, "2026-12-17": 2.7100},
        "EUR": {"2026-12-16": 4.4000, "2026-12-17": 4.4100},
        "GBP": {"2026-12-16": 5.2000, "2026-12-17": 5.2200},
        "JPY": {"2026-12-16": 2.6000, "2026-12-17": 2.6300},
    }

    def rate_route(self, rates=None):
        rates = rates or self.RATES

        def f(url):
            code = url.split("/exchange-rate/")[1].split("/")[0]
            date = url.split("/date/")[1].split("?")[0]
            mid = rates.get(code, {}).get(date)
            if mid is None:
                return 404, ""
            return 200, bnm_body(code, date, mid, 100 if code == "JPY" else 1)
        return f

    def opr_routes(self):
        body = json.dumps({"data": {"date": "2026-11-05", "new_opr_level": 2.75, "change_in_opr": 0}})
        return [("/public/opr", (200, body)), ("monetary-policy-statement-05112026", (200, "<html>"))]

    def test_finds_latest_record_after_a_weekend(self):
        self.use([("/exchange-rate/", self.rate_route())] + self.opr_routes())
        nums, miss = n.group_bnm(dt.date(2026, 12, 20))  # Sunday
        self.assertEqual(miss, [])
        usd = {r["key"]: r for r in nums}["usdmyr"]
        self.assertEqual((usd["obs_date"], usd["prior_date"]), ("2026-12-17", "2026-12-16"))
        self.assertEqual((usd["level"], usd["chg"], usd["pct"]), (4.125, 0.025, 0.61))
        self.assertEqual(usd["as_of"], "17 Dec, BNM 5pm middle")

    def test_all_seven_currencies_and_opr(self):
        self.use([("/exchange-rate/", self.rate_route())] + self.opr_routes())
        nums, _ = n.group_bnm(dt.date(2026, 12, 17))
        self.assertEqual([r["key"] for r in nums],
                         ["usdmyr", "sgdmyr", "cnymyr", "audmyr", "eurmyr", "gbpmyr", "jpymyr100", "opr"])
        jpy = {r["key"]: r for r in nums}["jpymyr100"]
        self.assertEqual((jpy["level"], jpy["chg"]), (2.63, 0.03))

    def test_jpy_quoted_per_unit_is_scaled_to_per_100(self):
        def f(url):
            if "/JPY/" in url:
                return 200, bnm_body("JPY", url.split("/date/")[1].split("?")[0], 0.0263, 1)
            return self.rate_route()(url)
        self.use([("/exchange-rate/", f)] + self.opr_routes())
        nums, _ = n.group_bnm(dt.date(2026, 12, 17))
        jpy = {r["key"]: r for r in nums}["jpymyr100"]
        self.assertAlmostEqual(jpy["level"], 2.63, places=4)

    def test_the_morning_before_the_5pm_rate_is_published(self):
        rates = {c: {d: v for d, v in m.items() if d != "2026-12-17"} for c, m in self.RATES.items()}
        self.use([("/exchange-rate/", self.rate_route(rates))] + self.opr_routes())
        nums, _ = n.group_bnm(dt.date(2026, 12, 17))
        usd = {r["key"]: r for r in nums}["usdmyr"]
        self.assertEqual(usd["obs_date"], "2026-12-16")  # the writer compares this with bursa_date

    def test_a_record_for_a_different_date_is_not_accepted(self):
        def f(url):
            return 200, bnm_body("USD", "2026-01-02", 4.0)  # whatever date is asked, the body says another
        self.use([("/exchange-rate/", f)] + self.opr_routes())
        nums, miss = n.group_bnm(dt.date(2026, 12, 17))
        self.assertEqual(nums, [])
        self.assertEqual(miss[0]["key"], "usdmyr")

    def test_one_currency_missing_keeps_the_rest(self):
        rates = dict(self.RATES)
        rates["GBP"] = {}
        self.use([("/exchange-rate/", self.rate_route(rates))] + self.opr_routes())
        nums, miss = n.group_bnm(dt.date(2026, 12, 17))
        self.assertEqual([m["key"] for m in miss], ["gbpmyr"])
        self.assertEqual(len(nums), 7)  # six rates and the OPR

    def test_cloudflare_block_marks_everything_missing(self):
        self.use([("api.bnm.gov.my", (403, "<html>Attention Required</html>"))])
        nums, miss = n.run_group("bnm", dt.date(2026, 12, 17))
        self.assertEqual(nums, [])
        self.assertEqual([m["key"] for m in miss],
                         ["usdmyr", "sgdmyr", "cnymyr", "audmyr", "eurmyr", "gbpmyr", "jpymyr100", "opr"])
        self.assertIn("403", miss[0]["reason"])

    def test_opr_row(self):
        self.use(self.opr_routes())
        r = n.bnm_opr()
        self.assertEqual((r["level"], r["chg_bp"], r["obs_date"]), (2.75, 0, "2026-11-05"))
        self.assertEqual(r["as_of"], "MPC 5 Nov 2026 (held)")
        self.assertTrue(r["url"].endswith("monetary-policy-statement-05112026"))

    def test_opr_url_is_null_when_it_does_not_open(self):
        body = json.dumps({"data": {"date": "2026-11-05", "new_opr_level": 2.75, "change_in_opr": -0.25}})
        self.use([("/public/opr", (200, body))])
        r = n.bnm_opr()
        self.assertIsNone(r["url"])
        self.assertIn("-25bp", r["as_of"])
        self.assertIn("could not be confirmed", r["url_note"])


MGS_CSV = """date,instrument,tenure,maturity,coupon,low,high,close,volume,daily_change
2026-12-18,mgs,10y,2036-10,3.92,3.83,3.84,3.83,10740000,0
2026-12-18,mgs,3y,2029-03,3.237,3.33,3.33,3.33,15000000,-0.03
2026-12-17,mgs,5y,2031-06,4.232,3.52,3.52,3.52,20000000,0.01
2026-12-21,gii,10y,2036-07,,3.87,3.91,3.91,921000000,0.05
2026-12-21,mgs,10y,2036-10,3.92,3.87,3.87,3.87,40000000,0.04
2026-12-21,mgs,20y,2046-04,3.987,4.24,4.25,4.25,62700000,0.05
2026-12-21,mgs,3y,2029-03,3.237,3.35,3.35,3.35,10000000,0.02
2026-12-22,mgs,10y,2036-10,3.92,3.9,3.9,3.90,1000000,0.03
"""
MYOR_CSV = """date,rate,reference_rate,aggregate_volume,index,average_1m,average_3m,average_6m,publication_date
2021-09-23,myor,,,1,,,,2021-09-24
2026-12-17,myor,2.76,1,1,,,,2026-12-18
2026-12-18,myor,2.75,1,1,,,,2026-12-21
2026-12-18,myor_i,2.70,1,1,,,,2026-12-21
"""


class BnmDataTests(Patched):
    ASOF = dt.date(2026, 12, 21)

    def test_mgs_closes_and_changes(self):
        self.use([("benchmark_yields_daily", (200, MGS_CSV))])
        nums, missing = n.group_mgs(self.ASOF)
        self.assertEqual(missing, [])
        by = {r["key"]: r for r in nums}
        self.assertEqual((by["mgs3"]["level"], by["mgs3"]["chg_bp"]), (3.35, 2))
        self.assertEqual((by["mgs10"]["level"], by["mgs10"]["chg_bp"]), (3.87, 4))
        self.assertEqual(by["mgs10"]["as_of"], "21 Dec close, vs 3.83% on 18 Dec")
        # no 5Y trade on 21 Dec: the older date shows in obs_date, so the writer leaves the row blank
        self.assertEqual(by["mgs5"]["obs_date"], "2026-12-17")

    def test_mgs_new_benchmark_bond_has_no_change(self):
        self.use([("benchmark_yields_daily", (200, MGS_CSV.replace("2026-12-21,mgs,10y,2036-10", "2026-12-21,mgs,10y,2037-04")))])
        row = [r for r in n.group_mgs(self.ASOF)[0] if r["key"] == "mgs10"][0]
        self.assertIsNone(row["chg_bp"])
        self.assertIn("new benchmark bond", row["as_of"])

    def test_myor_is_the_latest_published_and_says_so(self):
        self.use([("myor_daily", (200, MYOR_CSV))])
        (row,), missing = n.group_myor(self.ASOF)
        self.assertEqual((row["level"], row["chg_bp"], row["obs_date"]), (2.75, -1, "2026-12-18"))
        self.assertEqual(row["as_of"], "18 Dec (latest published; BNM posts MYOR the next business day)")
        self.assertEqual(n.group_myor(dt.date(2026, 12, 18))[0][0]["as_of"], "18 Dec")

    def test_blocked_files_are_missing_rows(self):
        self.use([("data.bnm.gov.my", (403, ""))])
        out = n.run(["mgs", "myor"], self.ASOF)
        self.assertEqual([m["key"] for m in out["missing"]], ["mgs3", "mgs5", "mgs10", "myor"])


class RunTests(Patched):
    def test_a_crashing_group_never_stops_the_others(self):
        self.use([("treasury.gov", (200, UST_CSV))])
        orig = n.RUNNERS["jgb"]
        n.RUNNERS["jgb"] = lambda asof: 1 / 0
        self.addCleanup(n.RUNNERS.__setitem__, "jgb", orig)
        out = n.run(["ust", "jgb"], dt.date(2026, 12, 17))
        self.assertEqual([r["key"] for r in out["numbers"]], ["ust2", "ust10"])
        self.assertEqual([m["key"] for m in out["missing"]], ["jgb10"])
        self.assertIn("unexpected error", out["missing"][0]["reason"])

    def test_network_error_is_reported_not_raised(self):
        self.use([("", n.SourceError("network error: down"))])
        out = n.run(["ecb"], dt.date(2026, 12, 17))
        self.assertEqual([m["key"] for m in out["missing"]], ["eurusd", "usdsgd", "ecb"])

    def test_output_is_json_and_exit_zero(self):
        self.use([("treasury.gov", (200, UST_CSV))])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = n.main(["--asof", "2026-12-17", "--groups", "ust"])
        self.assertEqual(code, 0)
        j = json.loads(buf.getvalue())
        self.assertEqual((j["v"], j["asof"], j["groups"]), (1, "2026-12-17", ["ust"]))

    def test_bad_arguments_exit_two(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(n.main(["--asof", "17-12-2026"]), 2)
            self.assertEqual(n.main(["--groups", "ust,nope"]), 2)


if __name__ == "__main__":
    unittest.main()
