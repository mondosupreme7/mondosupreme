#!/usr/bin/env python3
"""Privacy lint for pull requests. Standard library only.

Fails when ADDED lines (the '+' side of the diff vs the PR base) contain:
  ticker    whole-word, uppercase symbols from the SHADOW_EXCLUDE secret
  personal  name or email terms from the PRIVACY_TERMS secret
  brand     banned cruise-line and broker names (see BRAND_RES)

Never prints a matched term. Hits are reported as file:line and category only.
Loaded secret terms are passed through ::add-mask:: on GitHub Actions.

Modes:
  python3 .github/scripts/privacy_lint.py
      PR scan. Needs BASE_SHA. Used by ci-gate.
  python3 .github/scripts/privacy_lint.py --report [--categories brand]
      Whole-tree scan. Prints category, hit count, and file path only.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Brand strings live only here. This file is exempt from the brand category so
# the lint can name the terms it looks for.
BRAND_RES = (
    re.compile(r"(?<![A-Za-z0-9])royal caribbean(?![A-Za-z0-9])", re.I),
    re.compile(r"(?<![A-Za-z0-9])e\*trade(?![A-Za-z0-9])", re.I),
    re.compile(r"(?<![A-Za-z0-9])e-trade(?![A-Za-z0-9])", re.I),
    re.compile(r"(?<![A-Za-z0-9])etrade(?![A-Za-z0-9])", re.I),
)

# The lint source names the brand terms; scanning it would fail every edit.
# Internal cruise data keeps the operator strings the live pages already filter
# on. Brand checks skip these paths; ticker and personal checks still apply.
BRAND_EXEMPT = frozenset({
    ".github/scripts/privacy_lint.py",
    "scripts/update-cruise-positions.py",
    "scripts/update-canaveral-deals.py",
    ".github/workflows/cruise-positions.yml",
})


def brand_exempt(path):
    if path in BRAND_EXEMPT:
        return True
    return bool(path) and path.startswith("cruises/") and path.endswith(".json") and path.count("/") == 1


# Universe files legitimately list market symbols, including names that may
# also appear in SHADOW_EXCLUDE. Ticker hits in these paths are ignored.
TICKER_EXEMPT = frozenset({
    "scripts/universe.json",
})

# Time-zone and clock uses of the eastern abbreviation / morning-afternoon
# markers, plus the ElementTree alias. Tokens are joined at runtime so this
# source file does not itself contain those uppercase symbols.
# A ticker match is ignored only when that span sits inside one of these.
_TZ = "E" + "T"
_AM = "A" + "M"
_PM = "P" + "M"
_EST = "E" + "ST"
_EDT = "E" + "DT"
ALLOW_RES = (
    re.compile(r"\d\s*" + _TZ + r"\b"),
    re.compile(r"\b(?:" + _AM + r"|" + _PM + r")\s+" + _TZ + r"\b"),
    re.compile(r"\b" + _TZ + r"\)"),
    re.compile(r"\(" + _TZ + r"\)"),
    re.compile(r"\b(?:" + _EST + r"|" + _EDT + r"|" + _TZ + r")(?:/(?:" + _EST + r"|" + _EDT + r"|" + _TZ + r"))+\b"),
    re.compile(r"\b(?:" + _EST + r"|" + _EDT + r")/" + _TZ + r"\b"),
    re.compile(r"\b" + _TZ + r"/(?:" + _EST + r"|" + _EDT + r")\b"),
    re.compile(r"\bas " + _TZ + r"\b"),
    re.compile(r"\b" + _TZ + r"\s*="),
    re.compile(r"\b" + _TZ + r"\."),
    re.compile(r"\btzinfo\s*=\s*" + _TZ + r"\b"),
    re.compile(r"\d\s*(?:" + _AM + r"|" + _PM + r")\b"),
)

SKIP_SUFFIXES = (
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".woff", ".woff2",
    ".ttf", ".eot", ".pdf", ".zip", ".gz", ".bin", ".pyc",
)

CATEGORIES = ("ticker", "personal", "brand")

# Famous public figures can share a token with a personal term. Allow only the
# listed file plus a distinctive quote fragment, never a whole-file skip.
PERSONAL_ALLOW_LINES = {
    "quotes.js": (
        re.compile(r"We are each other's harvest"),
    ),
}


def warn(message):
    print(f"::warning::{message}")


def mask(value):
    if os.environ.get("GITHUB_ACTIONS") == "true" and value:
        print(f"::add-mask::{value}")


def parse_list(raw):
    """Split a secret on commas, semicolons, or any whitespace."""
    if raw is None:
        return []
    text = str(raw).strip()
    if not text:
        return []
    found = []
    seen = set()
    for item in re.split(r"[,;\s]+", text):
        term = item.strip().strip("\"'")
        if term and term not in seen:
            seen.add(term)
            found.append(term)
    return found


def load_tickers(raw=None):
    text = os.environ.get("SHADOW_EXCLUDE") if raw is None else raw
    tickers = []
    for item in parse_list(text):
        symbol = item.upper()
        if re.fullmatch(r"[A-Z][A-Z0-9.]{0,14}", symbol):
            tickers.append(symbol)
            mask(symbol)
            mask(item)
    return tickers


def load_personal(raw=None):
    text = os.environ.get("PRIVACY_TERMS") if raw is None else raw
    terms = parse_list(text)
    for term in terms:
        mask(term)
    return terms


def ticker_regex(symbol):
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(symbol) + r"(?![A-Za-z0-9_])")


def personal_regex(term):
    if "@" in term:
        return re.compile(re.escape(term), re.I)
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(term) + r"(?![A-Za-z0-9_])", re.I)


def allowed_span(line, start, end):
    for cre in ALLOW_RES:
        for match in cre.finditer(line):
            if match.start() <= start and end <= match.end():
                return True
    return False


def brand_hit(line):
    return any(cre.search(line) for cre in BRAND_RES)


def scan_line(line, tickers, personal, path, categories):
    hits = []
    if "brand" in categories and not brand_exempt(path) and brand_hit(line):
        hits.append("brand")
    if "ticker" in categories and path not in TICKER_EXEMPT:
        for symbol in tickers:
            for match in ticker_regex(symbol).finditer(line):
                if not allowed_span(line, match.start(), match.end()):
                    hits.append("ticker")
                    break
            if "ticker" in hits:
                break
    if "personal" in categories and not personal_allowed(path, line):
        for term in personal:
            if personal_regex(term).search(line):
                hits.append("personal")
                break
    return hits


def personal_allowed(path, line):
    for cre in PERSONAL_ALLOW_LINES.get(path, ()):
        if cre.search(line or ""):
            return True
    return False


def is_skipped_path(path):
    low = (path or "").lower()
    return low.endswith(SKIP_SUFFIXES)


def git(*args):
    res = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return res.returncode, res.stdout, res.stderr


def added_lines(base):
    """Yield (path, new_lineno, text) for '+' lines vs base. No context or removals."""
    code, out, _err = git("diff", "-U0", "--no-color", "--no-ext-diff", f"{base}...HEAD")
    if code != 0:
        code, out, _err = git("diff", "-U0", "--no-color", "--no-ext-diff", base, "HEAD")
        if code != 0:
            return None
    path = None
    lineno = 0
    rows = []
    for raw in out.splitlines():
        if raw.startswith("+++ "):
            target = raw[4:]
            if target == "/dev/null":
                path = None
            elif target.startswith("b/"):
                path = target[2:]
            else:
                path = target
            continue
        if raw.startswith("--- ") or raw.startswith("diff ") or raw.startswith("index "):
            continue
        if raw.startswith("@@"):
            match = re.search(r"\+(\d+)", raw)
            lineno = int(match.group(1)) if match else 0
            continue
        if path is None or is_skipped_path(path):
            continue
        if raw.startswith("+"):
            rows.append((path, lineno, raw[1:]))
            lineno += 1
        elif raw.startswith("-"):
            continue
        elif raw.startswith("\\"):
            continue
        else:
            lineno += 1
    return rows


def tracked_files():
    code, out, _err = git("ls-files")
    if code != 0:
        return []
    return [p for p in out.splitlines() if p]


def scan_rows(rows, tickers, personal, categories):
    findings = []
    for path, lineno, text in rows:
        for category in scan_line(text, tickers, personal, path, categories):
            findings.append((path, lineno, category))
    return findings


def scan_tree(tickers, personal, categories):
    counts = {}
    for path in tracked_files():
        if is_skipped_path(path):
            continue
        full = os.path.join(ROOT, path)
        try:
            with open(full, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for text in lines:
            for category in scan_line(text, tickers, personal, path, categories):
                counts[(category, path)] = counts.get((category, path), 0) + 1
    return counts


def active_categories(wanted, tickers, personal, skip_secrets):
    categories = [c for c in CATEGORIES if c in wanted]
    if skip_secrets or not tickers:
        if "ticker" in categories:
            warn("privacy lint: ticker category skipped (SHADOW_EXCLUDE missing or empty)")
            categories = [c for c in categories if c != "ticker"]
    if skip_secrets or not personal:
        if "personal" in categories:
            warn("privacy lint: personal category skipped (PRIVACY_TERMS missing or empty)")
            categories = [c for c in categories if c != "personal"]
    return categories


def write_summary(lines):
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary:
        return
    with open(summary, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def run_pr(categories_wanted):
    skip_secrets = os.environ.get("FORK_PR", "").strip().lower() in {"1", "true", "yes"}
    tickers = [] if skip_secrets else load_tickers()
    personal = [] if skip_secrets else load_personal()
    if skip_secrets:
        warn("privacy lint: fork PR has no secrets; ticker and personal categories skipped")
    categories = active_categories(categories_wanted, tickers, personal, skip_secrets)

    base = os.environ.get("BASE_SHA", "").strip()
    if not base or set(base) == {"0"}:
        print("privacy lint: no PR base; added-line scan skipped")
        return 0

    rows = added_lines(base)
    if rows is None:
        print("privacy lint: could not diff against the PR base")
        return 1

    findings = scan_rows(rows, tickers, personal, categories)
    if not findings:
        print(f"privacy lint: {len(rows)} added lines checked, no hits")
        return 0
    print(f"privacy lint: {len(findings)} hit(s) on added lines")
    for path, lineno, category in findings:
        print(f"  {path}:{lineno}  {category}")
    write_summary(
        ["### privacy lint failed", ""]
        + [f"- `{path}:{lineno}` {category}" for path, lineno, category in findings]
    )
    return 1


def run_report(categories_wanted):
    tickers = load_tickers()
    personal = load_personal()
    categories = active_categories(categories_wanted, tickers, personal, skip_secrets=False)
    counts = scan_tree(tickers, personal, categories)
    print("privacy report: category  count  path")
    lines = ["### privacy report", "", "| category | count | path |", "|---|---:|---|"]
    if not counts:
        print("privacy report: no hits")
        lines.append("| — | 0 | none |")
    else:
        for category, path in sorted(counts):
            n = counts[(category, path)]
            print(f"{category}  {n}  {path}")
            lines.append(f"| {category} | {n} | `{path}` |")
    write_summary(lines)
    return 0


def parse_categories(raw):
    if not raw:
        return list(CATEGORIES)
    wanted = []
    for item in re.split(r"[,;\s]+", raw.strip().lower()):
        if item in CATEGORIES and item not in wanted:
            wanted.append(item)
    return wanted or list(CATEGORIES)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Privacy lint (never prints matched terms)")
    parser.add_argument("--report", action="store_true", help="scan the whole tree")
    parser.add_argument("--categories", default="", help="ticker,personal,brand")
    args = parser.parse_args(argv)
    try:
        wanted = parse_categories(args.categories)
        if args.report:
            return run_report(wanted)
        return run_pr(wanted)
    except Exception:
        print("privacy lint: internal error")
        return 1


if __name__ == "__main__":
    sys.exit(main())
