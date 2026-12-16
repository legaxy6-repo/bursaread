#!/usr/bin/env python3
"""Print the title, final url, publish date and only the paragraphs of a web page that mention your terms.

usage: python3 tools/page_text.py URL [--grep TERM]... [--max-chars N] [--json] [--timeout S] [--no-cache]

It keeps a page out of a model's context: the whole page is fetched and cached here, and only the
paragraphs you ask for are printed. Python standard library only (3.8+).

Exit codes: 0 ok; 3 the server answered with an HTTP status of 400 or more; 4 network error or timeout;
5 an HTML page with fewer than 50 words of readable text (it probably needs a browser).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html.parser
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zlib

CACHE_DIR = "/tmp/dd-pages"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/124.0 Safari/537.36",
           "Accept-Language": "en", "Accept-Encoding": "identity"}
MAX_BODY = 8_000_000  # bytes read from one response

IGNORE = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg", "template"}
BREAK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "tr", "section", "article", "blockquote", "td"}
PUB_NAMES = {"pubdate", "publishdate", "date", "article.published", "parsely-pub-date"}


# ---------- extraction ----------
class _Extractor(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignored = []        # open ignored elements, innermost last
        self.in_title = False
        self.title_parts = []
        self.cur = []            # text of the paragraph being built
        self.paras = []
        self.metas = []          # attribute dicts of <meta> tags
        self.times = []          # datetime attributes of <time> tags

    def _end_para(self):
        text = " ".join("".join(self.cur).split())
        self.cur = []
        if text:
            self.paras.append(text)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta":
            self.metas.append(a)
        elif tag == "time" and a.get("datetime"):
            self.times.append(a["datetime"])
        if tag in IGNORE:
            self.ignored.append(tag)
            return
        if self.ignored:
            return
        if tag == "title":
            self.in_title = True
        if tag in BREAK:
            self._end_para()

    def handle_endtag(self, tag):
        if tag in IGNORE:
            if tag in self.ignored:  # close it and anything left open inside it
                while self.ignored and self.ignored.pop() != tag:
                    pass
            return
        if self.ignored:
            return
        if tag == "title":
            self.in_title = False
        if tag in BREAK:
            self._end_para()

    def handle_data(self, data):
        if self.ignored:
            return
        if self.in_title:
            self.title_parts.append(data)
        else:
            self.cur.append(data)


def _meta(metas, attr, values):
    for m in metas:
        if m.get(attr, "").strip().lower() in values and m.get("content", "").strip():
            return m["content"].strip()
    return ""


def extract(html_text):
    """-> {"title", "published", "paragraphs"} from an HTML page."""
    p = _Extractor()
    p.feed(html_text)
    p.close()
    p._end_para()
    seen, paras = set(), []
    for t in p.paras:
        if len(t.split()) >= 3 and t not in seen:
            seen.add(t)
            paras.append(t)
    title = " ".join("".join(p.title_parts).split()) or " ".join(_meta(p.metas, "property", {"og:title"}).split())
    published = (_meta(p.metas, "property", {"article:published_time"})
                 or _meta(p.metas, "name", PUB_NAMES)
                 or _meta(p.metas, "itemprop", {"datepublished"}))
    if not published:
        m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', html_text)
        published = m.group(1).strip() if m else ""
    if not published and p.times:
        published = p.times[0].strip()
    return {"title": title, "published": published, "paragraphs": paras}


def non_html_paragraphs(body):
    """Json, csv or plain text: the body split on blank lines (on lines, if it has no blank lines)."""
    paras = [x.strip() for x in re.split(r"\n\s*\n", body) if x.strip()]
    if len(paras) == 1 and "\n" in paras[0]:
        paras = [x.strip() for x in paras[0].split("\n") if x.strip()]
    return paras


def select(paragraphs, terms, max_chars):
    """-> (kept paragraphs, truncated).

    With terms, only paragraphs containing one (case-insensitive) are candidates; with none, all are.
    Candidates are kept in page order until `max_chars` (joined length) would be exceeded; a first
    paragraph that is too long on its own is cut. The flag says that candidates were left out.
    """
    low = [t.lower() for t in terms if t]
    cand = [p for p in paragraphs if not low or any(t in p.lower() for t in low)]
    kept, size = [], 0
    for p in cand:
        add = len(p) + (2 if kept else 0)
        if size + add > max_chars:
            if not kept:
                kept.append(p[:max_chars])
            return kept, True
        kept.append(p)
        size += add
    return kept, False


# ---------- fetching ----------
def _decode(raw, encoding):
    enc = (encoding or "").lower()
    if "gzip" in enc:
        raw = gzip.decompress(raw)
    elif "deflate" in enc:
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
    return raw.decode("utf-8", errors="replace")


def _is_html(content_type, body):
    ct = (content_type or "").lower()
    if "html" in ct:
        return True
    if ct and not ct.startswith("text/plain") and "octet" not in ct:
        return False
    head = body[:1024].lower()
    return "<html" in head or "<!doctype html" in head


def fetch(url, timeout):
    """GET the url. -> {"final_url", "status", "body", "content_type"}. Network errors raise."""
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = _decode(r.read(MAX_BODY), r.headers.get("Content-Encoding"))
            return {"final_url": r.geturl(), "status": r.status, "body": body,
                    "content_type": r.headers.get("Content-Type", "")}
    except urllib.error.HTTPError as e:
        try:
            body = _decode(e.read(MAX_BODY), e.headers.get("Content-Encoding") if e.headers else None)
        except Exception:
            body = ""
        return {"final_url": e.geturl() or url, "status": e.code, "body": body,
                "content_type": e.headers.get("Content-Type", "") if e.headers else ""}


def _cache_path(url):
    return os.path.join(CACHE_DIR, hashlib.sha1(url.encode("utf-8")).hexdigest() + ".json")


def load_page(url, timeout, use_cache=True):
    """-> {"url", "final_url", "status", "title", "published", "text", "html"}; text is the paragraphs
    joined by a blank line. Pages that answered with a status below 400 are cached."""
    path = _cache_path(url)
    if use_cache and os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                page = json.load(f)
            if isinstance(page, dict) and "text" in page:
                page.setdefault("html", True)
                return page
        except (OSError, ValueError):
            pass
    r = fetch(url, timeout)
    html_page = _is_html(r["content_type"], r["body"])
    if html_page:
        ex = extract(r["body"])
    else:
        ex = {"title": "", "published": "", "paragraphs": non_html_paragraphs(r["body"])}
    page = {"url": url, "final_url": r["final_url"], "status": r["status"], "title": ex["title"],
            "published": ex["published"], "text": "\n\n".join(ex["paragraphs"]), "html": html_page}
    if r["status"] < 400:
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            tmp = "{}.{}.tmp".format(path, os.getpid())
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(page, f, ensure_ascii=False)
            os.replace(tmp, path)
        except OSError:
            pass
    return page


# ---------- command line ----------
def published_date(published):
    return published[:10] if re.match(r"\d{4}-\d{2}-\d{2}", published or "") else "unknown"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="page_text.py", description="Print only the paragraphs of a page that you ask for.")
    ap.add_argument("url")
    ap.add_argument("--grep", action="append", default=[], metavar="TERM",
                    help="keep paragraphs containing TERM (case-insensitive); repeat for several")
    ap.add_argument("--max-chars", type=int, default=2500, help="most characters of body text to print (default 2500)")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--timeout", type=float, default=30, help="seconds to wait (default 30)")
    ap.add_argument("--no-cache", action="store_true", help="fetch again even if the page is cached")
    args = ap.parse_args(argv)
    try:
        page = load_page(args.url, args.timeout, use_cache=not args.no_cache)
    except (OSError, ValueError, EOFError, zlib.error, http.client.HTTPException) as e:  # incl. URLError, timeouts, bad url
        print("ERROR: {}".format(e), file=sys.stderr)
        return 4
    paras = page["text"].split("\n\n") if page["text"] else []
    words = sum(len(p.split()) for p in paras)
    status = page["status"]
    code = 0
    if status >= 400:
        code, kept, trunc = 3, [], False
    elif page.get("html", True) and words < 50:
        code, kept, trunc = 5, [], False
    else:
        kept, trunc = select(paras, args.grep, args.max_chars)
    pub = page["published"]
    if args.json:
        print(json.dumps({"url": page["url"], "final_url": page["final_url"], "status": status,
                          "title": page["title"], "published": pub, "published_date": published_date(pub),
                          "words": words, "paragraphs": kept, "truncated": trunc}, ensure_ascii=False))
        if code == 5:
            print("EMPTY: no readable text; the page may need a browser", file=sys.stderr)
        return code
    print("URL: {}".format(page["final_url"]))
    print("STATUS: {}".format(status))
    print("TITLE: {}".format(page["title"]))
    print("PUBLISHED: {} ({})".format(published_date(pub), pub or "not found"))
    print("WORDS: {}".format(words))
    if code == 3:
        return 3
    if code == 5:
        print("---")
        print("EMPTY: no readable text; the page may need a browser")
        return 5
    print("---")
    print("\n\n".join(kept))
    if trunc:
        print("[truncated]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
