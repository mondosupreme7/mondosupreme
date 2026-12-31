#!/usr/bin/env python3
"""Build /home-summary.json, the small homepage feed.

The homepage used to download stocks/oversold.json (about 4 MB) to show one
stock line and recipes/collections/backyard-chef-index.json (about 830 KB) to
show one recipe of the day. This writes only what home.js renders:

  stock.fetchedAt  copied from stocks/oversold.json, for the stale check
  stock.pick       the one row home.js topPick() chooses (symbol, price,
                   dayChange), or null when no row qualifies
  recipes          [id, title] pairs, in index order, filtered the same way
                   home.js filters them. The recipe of the day depends on the
                   visitor's New York date and the list length, so the list is
                   kept and home.js picks the day exactly as before.

Run by the stock screener and quote refresh workflows after they write
stocks/oversold.json, and by the daily Backyard Chef detect workflow so a
recipe batch merged without a rebuild is picked up within a day.
scripts/test_home_summary.py fails CI when the committed file is out of date.

  python3 scripts/build-home-summary.py          write home-summary.json
  python3 scripts/build-home-summary.py --check  exit 1 if it is out of date

Standard library only. Writes only when the content changed.
"""

from __future__ import annotations

import argparse
import json
import sys
from functools import cmp_to_key
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERSOLD = ROOT / "stocks" / "oversold.json"
RECIPE_INDEX = ROOT / "recipes" / "collections" / "backyard-chef-index.json"
OUT = ROOT / "home-summary.json"


def is_number(value):
    # JavaScript typeof x === 'number' (JSON has no NaN or Infinity).
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def js_compare(a, b):
    """Order like String.prototype.localeCompare for plain symbol text."""
    if a == b:
        return 0
    # Symbols are upper-case letters, digits, '.' and '-'. Case-insensitive
    # ordering with the lower-case form first matches localeCompare there.
    ka = [(c.lower(), 0 if c.islower() else 1) for c in a]
    kb = [(c.lower(), 0 if c.islower() else 1) for c in b]
    return -1 if ka < kb else 1


def top_pick(data):
    """Same choice as topPick() in home.js."""
    stocks = data.get("stocks") if isinstance(data, dict) else None
    rows = [r for r in stocks if isinstance(r, dict) and r.get("symbol") and is_number(r.get("price"))] if isinstance(stocks, list) else []

    def swing(r):
        return 1 if r.get("swingEligible") and is_number(r.get("swingScore")) and r.get("swingScore") >= 20 else 0

    def rank(r):
        if is_number(r.get("rankScore")):
            return r["rankScore"]
        score = r.get("score")
        # (a.score || 0): falsy values become 0.
        if not score or (isinstance(score, float) and score != score):
            return 0
        return score if is_number(score) else 0

    def cmp(a, b):
        if swing(a) != swing(b):
            return swing(b) - swing(a)
        left, right = rank(a), rank(b)
        if right != left:
            return -1 if right < left else 1
        return js_compare(str(a.get("symbol")), str(b.get("symbol")))

    rows.sort(key=cmp_to_key(cmp))
    return rows[0] if rows else None


def build_stock(data):
    pick = top_pick(data)
    out = {"fetchedAt": data.get("fetchedAt") if isinstance(data, dict) else None}
    if pick is None:
        out["pick"] = None
    else:
        row = {"symbol": pick.get("symbol"), "price": pick.get("price")}
        if "dayChange" in pick:
            row["dayChange"] = pick.get("dayChange")
        out["pick"] = row
    return out


def recipe_rows(data):
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    out = []
    for row in items:
        # home.js keeps rows where row && row[0] && String(row[1] || '').trim().
        if not isinstance(row, list) or not row or not row[0]:
            continue
        title = row[1] if len(row) > 1 else None
        if not isinstance(title, str) or not title.strip():
            continue
        out.append([row[0], title])
    return out


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def build():
    doc = {
        "about": "Homepage summary: the top screened stock line and the Backyard Chef recipe list. Built by scripts/build-home-summary.py.",
        "stock": build_stock(load(OVERSOLD)),
        "recipes": recipe_rows(load(RECIPE_INDEX)),
    }
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 when home-summary.json is out of date")
    args = parser.parse_args(argv)
    text = build()
    current = OUT.read_text(encoding="utf-8") if OUT.exists() else None
    if args.check:
        if current != text:
            print("home-summary.json is out of date. Run: python3 scripts/build-home-summary.py")
            return 1
        print("home-summary.json is up to date.")
        return 0
    if current == text:
        print("home-summary.json unchanged.")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print("Wrote home-summary.json (%d bytes)." % len(text.encode("utf-8")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
