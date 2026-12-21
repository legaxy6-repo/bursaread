#!/usr/bin/env python3
"""Write a saved collection listing out as one file per document.

usage: python3 tools/dd_split.py --out DIR --collection NAME FILE [FILE ...]

The artifact database tool (db_list or db_query with as_file true) saves a collection as one text file,
one JSON object per line: {"id", "data", "version", "updatedAt", ...}. The site build, dd_rules.py and
dd_expect.py read DIR/<collection>/<doc_id>.json instead, so this writes each line's "data" to
DIR/NAME/<id>.json, formatted exactly as the old exports were (sorted keys, 2-space indent, UTF-8, final
newline), so unchanged documents give no git change. A file holding {"docs": [...]} also works.
Several FILEs (pages of one listing) are allowed. Existing files are overwritten, never deleted.
Prints one line, "NAME: N documents written to DIR/NAME". Exit 0 on success, 1 if a FILE could not be
read or held no documents, 2 on a bad argument. Standard library only (Python 3.8+).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def entries(path):
    """Yield (id, data) pairs from one saved listing file."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    stripped = text.strip()
    if stripped.startswith("{") and '"docs"' in stripped[:200]:
        try:
            whole = json.loads(stripped)
        except ValueError:
            whole = None
        if isinstance(whole, dict) and isinstance(whole.get("docs"), list):
            for d in whole["docs"]:
                if isinstance(d, dict):
                    yield d.get("id"), d.get("data")
            return
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            yield d.get("id"), d.get("data")


def render(data):
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def split(out_dir, collection, files):
    """Write the documents; return (written, skipped). Raises OSError on an unreadable file."""
    target = os.path.join(out_dir, collection)
    os.makedirs(target, exist_ok=True)
    written = skipped = 0
    for f in files:
        for doc_id, data in entries(f):
            if not isinstance(doc_id, str) or not SAFE_ID.match(doc_id) or not isinstance(data, dict):
                skipped += 1
                continue
            with open(os.path.join(target, doc_id + ".json"), "w", encoding="utf-8") as fh:
                fh.write(render(data))
            written += 1
    return written, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description="Write a saved collection listing out as one file per document.")
    ap.add_argument("--out", required=True, help="the data folder, e.g. site/data or /tmp/dd-data")
    ap.add_argument("--collection", required=True, help="the folder name to write into, e.g. editions")
    ap.add_argument("files", nargs="+", help="the file(s) the database tool saved")
    a = ap.parse_args(argv)
    if not SAFE_NAME.match(a.collection):
        print("ERROR: bad collection name: " + a.collection)
        return 2
    try:
        n, skipped = split(a.out, a.collection, a.files)
    except OSError as e:
        print("ERROR: could not read or write: {}".format(e))
        return 1
    note = " ({} skipped: no usable id or data)".format(skipped) if skipped else ""
    print("{}: {} documents written to {}{}".format(a.collection, n, os.path.join(a.out, a.collection), note))
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
