import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import dd_expect  # noqa: E402

D = "2026-12-17"


def put(root, coll, doc_id, data, wrap=False):
    d = os.path.join(root, coll)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, doc_id + ".json"), "w", encoding="utf-8") as fh:
        json.dump({"id": doc_id, "data": data} if wrap else data, fh)


def full_am(root, wrap=False):
    put(root, "editions", D, {"bursa_date": "2026-12-16"}, wrap)
    put(root, "closes", "2026-12-16", {"klci": 1}, wrap)
    for a in dd_expect.AREAS:
        put(root, "reads", "{}-{}".format(a, D), {"area": a}, wrap)
    put(root, "checks", D + "-am", {"run": "am"}, wrap)


class ExpectTests(unittest.TestCase):
    def test_complete_morning_set_is_empty(self):
        for wrap in (False, True):
            with tempfile.TemporaryDirectory() as r:
                full_am(r, wrap)
                self.assertEqual(dd_expect.missing(r, D, "am"), [])

    def test_empty_directory_lists_the_edition_reads_and_check(self):
        with tempfile.TemporaryDirectory() as r:
            m = dd_expect.missing(r, D, "am")
            self.assertIn("editions/" + D, m)
            self.assertIn("reads/gl-" + D, m)
            self.assertIn("checks/{}-am".format(D), m)
            self.assertFalse(any(x.startswith("closes/") for x in m))

    def test_missing_closes_row_named_by_the_edition(self):
        with tempfile.TemporaryDirectory() as r:
            full_am(r)
            os.remove(os.path.join(r, "closes", "2026-12-16.json"))
            self.assertEqual(dd_expect.missing(r, D, "am"), ["closes/2026-12-16"])

    def test_unreadable_file_counts_as_missing(self):
        with tempfile.TemporaryDirectory() as r:
            full_am(r)
            with open(os.path.join(r, "reads", "sg-{}.json".format(D)), "w") as fh:
                fh.write("{not json")
            self.assertEqual(dd_expect.missing(r, D, "am"), ["reads/sg-" + D])

    def test_ended_china_and_japan_reads_are_not_expected(self):
        with tempfile.TemporaryDirectory() as r:
            m = dd_expect.missing(r, D, "am")
            self.assertEqual([x for x in m if x.startswith("reads/")], ["reads/{}-{}".format(a, D) for a in ("us", "sg", "eu", "gl")])

    def test_us_mode_needs_the_us_open_block(self):
        with tempfile.TemporaryDirectory() as r:
            put(r, "reads", "us-" + D, {"area": "us"})
            put(r, "checks", D + "-us", {"run": "us_open"})
            self.assertEqual(dd_expect.missing(r, D, "us"), ["reads/us-{} (us_open)".format(D)])
            put(r, "reads", "us-" + D, {"area": "us", "us_open": {"setup": "x"}})
            self.assertEqual(dd_expect.missing(r, D, "us"), [])

    def test_main_prints_one_line_only_when_something_is_missing(self):
        with tempfile.TemporaryDirectory() as r:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(dd_expect.main(["--data", r, "--date", D, "--mode", "us"]), 0)
            self.assertTrue(buf.getvalue().startswith("MISSING: reads/us-" + D))
            self.assertEqual(buf.getvalue().count("\n"), 1)
            full_am(r)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                dd_expect.main(["--data", r, "--date", D, "--mode", "am"])
            self.assertEqual(buf.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
