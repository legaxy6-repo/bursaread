import json
import os
import sys
import tempfile
import unittest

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

    def run(self, date=DATE, mode="am"):
        docs, errors = dd_rules.load_docs(self.dir)
        out = dd_rules.run(docs, date, mode, bnm=False, timeout=1)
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
        self.assertEqual(len(out["docs"]), 8)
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


if __name__ == "__main__":
    unittest.main()
