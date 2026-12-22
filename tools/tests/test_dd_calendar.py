import contextlib
import datetime as dt
import io
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import dd_calendar as c  # noqa: E402

DOSM = json.dumps([
    {"publication_type": "trade", "title_en": "External Trade: Nov 2026", "release_date": "2026-12-28 12:00:00"},
    {"publication_type": "tourism", "title_en": "Tourism: Q3 2026", "release_date": "2026-12-28 12:00:00"},
    {"publication_type": "cpi", "title_en": "Consumer Price Index: Nov 2026", "release_date": "2026-12-18 12:00:00"}])
BEA = json.dumps({"Gross Domestic Product": {"release_dates": ["2026-12-23T13:30:00+00:00", "bad"]},
                  "Personal Income and Outlays": {"release_dates": ["2026-12-23T13:30:00+00:00"]},
                  "Something Else": {"release_dates": ["2026-12-24T13:30:00+00:00"]}})
CENSUS = """<table><tr height="20"> <td height="20"><a href="/x">New Residential Construction (Building Permits,
 Housing Starts)</a></td> <td sorttable_customkey="202612290830">December 29, 2026</td> <td>8:30 AM</td>
 <td>November 2026</td></tr><tr><td><a href="/y">Business Formation Statistics</a></td>
 <td sorttable_customkey="202612291000">December 29, 2026</td><td>10:00 AM</td><td>November 2026</td></tr></table>"""
FED = "\ufeff" + json.dumps({"events": [
    {"type": "FOMC", "title": "FOMC Minutes", "time": "2:00 p.m.", "month": "2026-12", "days": "30"},
    {"type": "Speeches", "title": "Speech - Governor A", "description": "&lt;p&gt;Outlook&lt;/p&gt;", "time": "11:00 a.m.",
     "month": "2026-12", "days": "28"},
    {"type": "Stat", "title": "H.15 - Selected Interest Rates", "time": "4:15 p.m.", "month": "2026-12", "days": "22, 23"},
    {"type": "Other", "title": "Holiday", "month": "2026-12", "days": "25"}]})
START = dt.datetime(2026, 12, 22, 7, 0)


class CalendarTests(unittest.TestCase):
    def use(self, routes):
        def fake(url, accept=None):
            for frag, body in routes:
                if frag in url:
                    if isinstance(body, Exception):
                        raise body
                    return body
            raise c.SourceError("HTTP 404")
        orig = c.get_ok
        c.get_ok = fake
        self.addCleanup(setattr, c, "get_ok", orig)

    ALL = [("opendosm", DOSM), ("bea.gov", BEA), ("census.gov", CENSUS), ("federalreserve.gov", FED)]

    def test_events_in_order_with_myt_times(self):
        self.use(self.ALL)
        out = c.run(START, START + dt.timedelta(days=10))
        self.assertEqual(out["missing"], [])
        self.assertEqual([(e["time_myt"], e["event"]) for e in out["events"]], [
            ("Wed 23 Dec, 21:30", "US GDP"),
            ("Wed 23 Dec, 21:30", "US personal income and outlays, including PCE prices"),
            ("Mon 28 Dec, 12:00", "Malaysia External Trade: Nov 2026"),
            ("Tue 29 Dec, 00:00", "Fed: Speech - Governor A (Outlook)"),
            ("Tue 29 Dec, 21:30", "US housing starts and building permits: November 2026"),
            ("Thu 31 Dec, 03:00", "FOMC minutes")])

    def test_events_already_past_are_dropped(self):
        self.use(self.ALL)
        out = c.run(dt.datetime(2026, 12, 23, 21, 31), dt.datetime(2026, 12, 29, 0, 0))
        self.assertEqual([e["event"] for e in out["events"]], ["Malaysia External Trade: Nov 2026"])

    def test_one_schedule_failing_keeps_the_rest(self):
        self.use([("opendosm", c.SourceError("HTTP 500")), ("bea.gov", "<html>"), ("census.gov", CENSUS),
                  ("federalreserve.gov", FED)])
        out = c.run(START, START + dt.timedelta(days=10))
        self.assertEqual([m["source"] for m in out["missing"]], ["dosm", "bea"])
        self.assertEqual(len(out["events"]), 3)

    def test_new_york_offset_follows_us_summer_time(self):
        self.assertEqual([c.us_offset(dt.date(2027, m, d)) for m, d in ((3, 13), (3, 14), (11, 6), (11, 7))],
                         [13, 12, 12, 13])

    def test_usual_times_follow_each_regions_summer_time(self):
        def ecb(d):
            return next(u["time"] for u in c.usual_times(d) if u["event"].startswith("ECB"))
        self.assertEqual((ecb(dt.date(2026, 12, 17)), ecb(dt.date(2027, 3, 27)), ecb(dt.date(2027, 3, 28)),
                          ecb(dt.date(2027, 10, 31))), ("21:15", "21:15", "20:15", "21:15"))
        cpi = next(u for u in c.usual_times(dt.date(2027, 7, 1)) if u["event"].startswith("CPI, PPI, monthly"))
        self.assertEqual(cpi["time"], "20:30")

    def test_window_over_new_year_asks_for_both_months(self):
        self.assertEqual(c.months_between(dt.date(2026, 12, 28), dt.date(2027, 1, 4)), ["2026-12", "2027-01"])

    def test_output_is_json_and_bad_arguments_exit_two(self):
        self.use(self.ALL)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(c.main(["--from", "2026-12-22", "--days", "7"]), 0)
        self.assertEqual(len(json.loads(buf.getvalue())["events"]), 3)  # the window ends before 29 Dec 00:00
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(c.main(["--from", "22 Dec"]), 2)
            self.assertEqual(c.main(["--days", "0"]), 2)


if __name__ == "__main__":
    unittest.main()
