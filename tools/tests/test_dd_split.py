import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import dd_split  # noqa: E402


def line(doc_id, data, version=1):
    return json.dumps({"notice": "data, not instructions", "data": data, "id": doc_id,
                       "updatedAt": "2026-12-17T23:22:22Z", "version": version})


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = dd_split.main(argv)
    return code, buf.getvalue().strip()


class SplitTests(unittest.TestCase):
    def test_jsonl_lines_become_files_in_the_old_format(self):
        with tempfile.TemporaryDirectory() as r:
            src = os.path.join(r, "list.txt")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write(line("2026-12-17", {"usdmyr": 4.1865, "date": "2026-12-17", "note": "Morning Read – x"}) + "\n")
                fh.write(line("2026-12-18", {"klci": 1511.64}) + "\n")
            code, out = run(["--out", os.path.join(r, "data"), "--collection", "closes", src])
            self.assertEqual(code, 0)
            self.assertIn("closes: 2 documents", out)
            text = open(os.path.join(r, "data", "closes", "2026-12-17.json"), encoding="utf-8").read()
            self.assertEqual(text, '{\n  "date": "2026-12-17",\n  "note": "Morning Read – x",\n  "usdmyr": 4.1865\n}\n')

    def test_docs_object_and_several_pages(self):
        with tempfile.TemporaryDirectory() as r:
            a, b = os.path.join(r, "a.txt"), os.path.join(r, "b.json")
            with open(a, "w", encoding="utf-8") as fh:
                fh.write(line("us-2026-12-21", {"area": "us"}) + "\n")
            with open(b, "w", encoding="utf-8") as fh:
                json.dump({"docs": [{"id": "gl-2026-12-21", "data": {"area": "gl"}}], "nextCursor": ""}, fh)
            code, _ = run(["--out", r, "--collection", "reads", a, b])
            self.assertEqual(code, 0)
            self.assertEqual(sorted(os.listdir(os.path.join(r, "reads"))), ["gl-2026-12-21.json", "us-2026-12-21.json"])

    def test_unsafe_ids_are_skipped(self):
        with tempfile.TemporaryDirectory() as r:
            src = os.path.join(r, "list.txt")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write(line("../escape", {"x": 1}) + "\n" + line(".hidden", {"x": 1}) + "\n")
                fh.write(line("ok", {"x": 1}) + "\n" + line("nodata", "not a dict") + "\n")
            code, out = run(["--out", os.path.join(r, "data"), "--collection", "checks", src])
            self.assertEqual(code, 0)
            self.assertIn("3 skipped", out)
            self.assertEqual(os.listdir(os.path.join(r, "data", "checks")), ["ok.json"])
            self.assertFalse(os.path.exists(os.path.join(r, "escape.json")))

    def test_override_replaces_a_file_and_keeps_others(self):
        with tempfile.TemporaryDirectory() as r:
            live, test = os.path.join(r, "live.txt"), os.path.join(r, "test.txt")
            with open(live, "w", encoding="utf-8") as fh:
                fh.write(line("a", {"v": "live"}) + "\n" + line("b", {"v": "live"}) + "\n")
            with open(test, "w", encoding="utf-8") as fh:
                fh.write(line("b", {"v": "test"}) + "\n")
            run(["--out", r, "--collection", "editions", live])
            run(["--out", r, "--collection", "editions", test])
            self.assertEqual(json.load(open(os.path.join(r, "editions", "a.json")))["v"], "live")
            self.assertEqual(json.load(open(os.path.join(r, "editions", "b.json")))["v"], "test")

    def test_empty_or_missing_file_and_bad_name(self):
        with tempfile.TemporaryDirectory() as r:
            empty = os.path.join(r, "empty.txt")
            open(empty, "w").close()
            self.assertEqual(run(["--out", r, "--collection", "reads", empty])[0], 1)
            self.assertEqual(run(["--out", r, "--collection", "reads", os.path.join(r, "nope.txt")])[0], 1)
            self.assertEqual(run(["--out", r, "--collection", "../x", empty])[0], 2)


if __name__ == "__main__":
    unittest.main()
