#!/usr/bin/env python3
"""List the documents that should exist for a date but don't.

usage: python3 tools/dd_expect.py --data DIR --date YYYY-MM-DD --mode {am,us,auto}

DIR holds editions/, reads/, closes/ and checks/, one <doc_id>.json per document (raw or {"id", "data"}).
  am : the edition, its closes row, the six area reads and the morning check.
  us : the US Open block on the US read and the US Open check.
  auto: am before 12:00 Malaysia time, otherwise us.
Prints one line, "MISSING: a, b", when something is absent and nothing otherwise. Always exits 0.
Standard library only (Python 3.8+).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

AREAS = ("us", "cn", "jp", "sg", "eu", "gl")


def read_doc(data_dir, collection, doc_id):
    """The document's data dict, or None if the file is missing or unreadable."""
    path = os.path.join(data_dir, collection, doc_id + ".json")
    try:
        with open(path, encoding="utf-8") as fh:
            j = json.load(fh)
    except (OSError, ValueError):
        return None
    if isinstance(j, dict) and isinstance(j.get("data"), dict) and "id" in j:
        j = j["data"]
    return j if isinstance(j, dict) else None


def missing(data_dir, date, mode):
    out = []
    if mode == "am":
        ed = read_doc(data_dir, "editions", date)
        if ed is None:
            out.append("editions/" + date)
        else:
            bd = ed.get("bursa_date")
            if isinstance(bd, str) and bd and read_doc(data_dir, "closes", bd) is None:
                out.append("closes/" + bd)
        for a in AREAS:
            if read_doc(data_dir, "reads", "{}-{}".format(a, date)) is None:
                out.append("reads/{}-{}".format(a, date))
        if read_doc(data_dir, "checks", date + "-am") is None:
            out.append("checks/{}-am".format(date))
    else:
        us = read_doc(data_dir, "reads", "us-" + date)
        if us is None or not isinstance(us.get("us_open"), dict):
            out.append("reads/us-{} (us_open)".format(date))
        if read_doc(data_dir, "checks", date + "-us") is None:
            out.append("checks/{}-us".format(date))
    return out


def myt_now():
    return datetime.now(timezone.utc) + timedelta(hours=8)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", required=True)
    ap.add_argument("--date", default=None)
    ap.add_argument("--mode", choices=("am", "us", "auto"), default="auto")
    a = ap.parse_args(argv)
    now = myt_now()
    date = a.date or now.strftime("%Y-%m-%d")
    mode = a.mode if a.mode != "auto" else ("am" if now.hour < 12 else "us")
    m = missing(a.data, date, mode)
    if m:
        print("MISSING: " + ", ".join(m))
    return 0


if __name__ == "__main__":
    sys.exit(main())
