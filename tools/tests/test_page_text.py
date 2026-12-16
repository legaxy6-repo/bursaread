import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import page_text  # noqa: E402

with open(os.path.join(HERE, "fixtures", "article.html"), encoding="utf-8") as _f:
    ARTICLE = _f.read()

KLCI_PARA = "The FBM KLCI fell 13.64 points to 1,582.41 as S&P 500 futures slipped."
# The fixture is short on purpose; the command-line tests need a page past the 50-word floor.
FILLER = " ".join("word%d" % i for i in range(40))
PADDED = ARTICLE.replace("</article>", "<p>%s</p></article>" % FILLER)


class TestExtract(unittest.TestCase):
    def setUp(self):
        self.ex = page_text.extract(ARTICLE)

    def test_title_and_published(self):
        self.assertEqual(self.ex["title"], "Bursa ends lower")
        self.assertEqual(self.ex["published"], "2026-12-04 18:12:00")  # article:published_time beats name=date
        self.assertEqual(page_text.published_date(self.ex["published"]), "2026-12-04")

    def test_ignored_elements_are_absent(self):
        text = " ".join(self.ex["paragraphs"])
        for bad in ("widget loaded", "color: red", "ticker bar", "Home", "prices page", "disclaimer"):
            self.assertNotIn(bad, text)

    def test_charrefs_are_decoded(self):
        self.assertIn(KLCI_PARA, self.ex["paragraphs"])

    def test_short_paragraphs_and_duplicates_dropped(self):
        paras = self.ex["paragraphs"]
        self.assertNotIn("Too short", paras)
        self.assertEqual(len(paras), len(set(paras)))
        self.assertEqual(len(paras), 4)  # the h1 and three distinct p

    def test_og_title_fallback_and_published_fallbacks(self):
        ex = page_text.extract('<meta property="og:title" content="From og"><p>one two three four</p>')
        self.assertEqual((ex["title"], ex["published"]), ("From og", ""))
        ex = page_text.extract('<meta name="parsely-pub-date" content="2026-12-05T01:00:00Z">')
        self.assertEqual(ex["published"], "2026-12-05T01:00:00Z")
        ex = page_text.extract('<meta itemprop="datePublished" content="2026-12-06">')
        self.assertEqual(ex["published"], "2026-12-06")
        ex = page_text.extract('<script type="application/ld+json">{"datePublished": "2026-12-07T03:00:00+08:00"}</script>')
        self.assertEqual(ex["published"], "2026-12-07T03:00:00+08:00")
        ex = page_text.extract('<time datetime="2026-12-08T10:00">8 Dec</time>')
        self.assertEqual(ex["published"], "2026-12-08T10:00")

    def test_published_date_unknown(self):
        self.assertEqual(page_text.published_date(""), "unknown")
        self.assertEqual(page_text.published_date("Fri, 4 Dec 2026"), "unknown")

    def test_unclosed_ignored_element_does_not_hide_the_rest_forever(self):
        ex = page_text.extract("<nav><div>menu words here</div></nav><p>visible text of the page</p>")
        self.assertEqual(ex["paragraphs"], ["visible text of the page"])

    def test_block_tags_split_paragraphs(self):
        ex = page_text.extract("<div>first line here<br>second line here</div><ul><li>item one two</li></ul>")
        self.assertEqual(ex["paragraphs"], ["first line here", "second line here", "item one two"])


class TestSelect(unittest.TestCase):
    def setUp(self):
        self.paras = page_text.extract(ARTICLE)["paragraphs"]

    def test_grep_keeps_only_matching_paragraph(self):
        self.assertEqual(page_text.select(self.paras, ["klci"], 2500), ([KLCI_PARA], False))

    def test_no_terms_keeps_from_the_start(self):
        kept, trunc = page_text.select(self.paras, [], 2500)
        self.assertEqual((kept, trunc), (self.paras, False))

    def test_max_chars_truncates(self):
        kept, trunc = page_text.select(self.paras, [], 20)
        self.assertEqual((kept, trunc), ([self.paras[0][:20]], True))

    def test_stops_before_exceeding(self):
        a, b = "a" * 30, "b" * 30
        self.assertEqual(page_text.select([a, b], [], 62), ([a, b], False))   # 30 + 2 + 30
        self.assertEqual(page_text.select([a, b], [], 61), ([a], True))

    def test_several_terms(self):
        kept, _ = page_text.select(self.paras, ["fed decision", "bursa malaysia"], 2500)
        self.assertEqual(len(kept), 2)


class TestNonHtml(unittest.TestCase):
    def test_blank_line_split_and_line_fallback(self):
        self.assertEqual(page_text.non_html_paragraphs("one\ntwo\n\nthree"), ["one\ntwo", "three"])
        self.assertEqual(page_text.non_html_paragraphs("Date,10 Yr\n12/03/2026,5.07\n12/04/2026,5.08\n"),
                         ["Date,10 Yr", "12/03/2026,5.07", "12/04/2026,5.08"])


class TestMain(unittest.TestCase):
    """The command line, with the network replaced and a throwaway cache."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(page_text, "CACHE_DIR", os.path.join(tmp.name, "cache"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def call(self, argv, resp=None, exc=None):
        resp = resp or {"final_url": "https://example.test/final", "status": 200, "body": PADDED,
                        "content_type": "text/html; charset=utf-8"}
        fake = mock.Mock(side_effect=exc) if exc else mock.Mock(return_value=resp)
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(page_text, "fetch", fake), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = page_text.main(["https://example.test/a"] + argv)
        return code, out.getvalue(), err.getvalue(), fake

    def test_text_output(self):
        code, out, _, _ = self.call(["--grep", "KLCI"])
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [
            "URL: https://example.test/final", "STATUS: 200", "TITLE: Bursa ends lower",
            "PUBLISHED: 2026-12-04 (2026-12-04 18:12:00)", "WORDS: 81", "---", KLCI_PARA])

    def test_truncated_marker_and_json(self):
        code, out, _, _ = self.call(["--max-chars", "20"])
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("[truncated]\n"))
        code, out, _, _ = self.call(["--grep", "klci", "--json"])
        j = json.loads(out)
        self.assertEqual((j["status"], j["title"], j["published_date"], j["truncated"], j["paragraphs"]),
                         (200, "Bursa ends lower", "2026-12-04", False, [KLCI_PARA]))
        self.assertEqual(sorted(j), ["final_url", "paragraphs", "published", "published_date", "status", "title",
                                     "truncated", "url", "words"])

    def test_cache_is_used_unless_no_cache(self):
        _, _, _, fake = self.call(["--grep", "KLCI"])
        self.assertEqual(fake.call_count, 1)
        _, out, _, fake2 = self.call(["--grep", "Fed"])      # a new fake, but the page is cached
        self.assertEqual(fake2.call_count, 0)
        self.assertIn("Analysts expect", out)
        _, _, _, fake3 = self.call(["--no-cache"])
        self.assertEqual(fake3.call_count, 1)
        path = page_text._cache_path("https://example.test/a")
        with open(path, encoding="utf-8") as f:
            self.assertEqual(sorted(json.load(f)), ["final_url", "html", "published", "status", "text", "title", "url"])

    def test_http_error_exits_3_without_body(self):
        code, out, _, _ = self.call([], resp={"final_url": "https://example.test/a", "status": 403,
                                              "body": "<title>Just a moment...</title><p>Enable JavaScript and cookies</p>",
                                              "content_type": "text/html"})
        self.assertEqual(code, 3)
        self.assertIn("STATUS: 403", out)
        self.assertIn("TITLE: Just a moment...", out)
        self.assertNotIn("---", out)
        self.assertFalse(os.path.exists(page_text._cache_path("https://example.test/a")))  # errors are not cached

    def test_network_error_exits_4(self):
        code, out, err, _ = self.call([], exc=TimeoutError("timed out"))
        self.assertEqual((code, out, err), (4, "", "ERROR: timed out\n"))

    def test_empty_html_exits_5(self):
        code, out, _, _ = self.call([], resp={"final_url": "https://example.test/a", "status": 200,
                                              "body": "<html><title>App</title><body><div id=root></div></body></html>",
                                              "content_type": "text/html"})
        self.assertEqual(code, 5)
        self.assertTrue(out.rstrip().endswith("EMPTY: no readable text; the page may need a browser"))

    def test_csv_is_not_empty_and_needs_no_minimum(self):
        code, out, _, _ = self.call(["--grep", "12/04/2026"], resp={
            "final_url": "https://example.test/a", "status": 200, "content_type": "text/csv",
            "body": "Date,10 Yr\n12/03/2026,5.07\n12/04/2026,5.08\n"})
        self.assertEqual(code, 0)
        self.assertTrue(out.rstrip().endswith("12/04/2026,5.08"))
        self.assertNotIn("12/03/2026", out)


if __name__ == "__main__":
    unittest.main()
