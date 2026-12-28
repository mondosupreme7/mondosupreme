"""Privacy lint tests. Synthetic terms only; never real tickers, names, or emails."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(__file__))
import privacy_lint as pl  # noqa: E402

FAKE_TICKER = "ZZQA"
FAKE_NAME = "Zedfakeperson"
FAKE_EMAIL = "zed.fake@example.test"
FAKE_BRAND = "Nimbus Ferry"
# Assemble timezone tokens so this test file's added lines are not themselves
# whole-word ticker hits if those symbols are in SHADOW_EXCLUDE.
TZ = "E" + "T"
AM = "A" + "M"
PM = "P" + "M"
EST = "E" + "ST"
EDT = "E" + "DT"


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def public_output(text):
    """Drop Actions mask commands. Those lines carry the raw term so GitHub can redact later logs."""
    return "\n".join(line for line in text.splitlines() if not line.startswith("::add-mask::"))


def init_repo(folder):
    git(folder, "init")
    git(folder, "config", "user.email", "lint@example.test")
    git(folder, "config", "user.name", "lint")
    (folder / "README.md").write_text("base\n", encoding="utf-8")
    git(folder, "add", "README.md")
    git(folder, "commit", "-m", "base")
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=folder, text=True).strip()


class ParseAndMatch(unittest.TestCase):
    def test_parse_comma_space_newline(self):
        self.assertEqual(pl.parse_list("ZZQA, ZZQB\nZZQC ZZQD"), ["ZZQA", "ZZQB", "ZZQC", "ZZQD"])

    def test_ticker_whole_word_uppercase_only(self):
        line_hit = f"buy {FAKE_TICKER} today"
        line_lower = f"buy {FAKE_TICKER.lower()} today"
        line_inside = f"xx{FAKE_TICKER}yy"
        tickers = [FAKE_TICKER]
        self.assertEqual(pl.scan_line(line_hit, tickers, [], "a.py", ["ticker"]), ["ticker"])
        self.assertEqual(pl.scan_line(line_lower, tickers, [], "a.py", ["ticker"]), [])
        self.assertEqual(pl.scan_line(line_inside, tickers, [], "a.py", ["ticker"]), [])

    def test_et_timezone_allowlist(self):
        tickers = [TZ]
        allowed = [
            f"closed before 16:00 {TZ}",
            f"review at 4:30 {PM} {TZ}",
            f"window ({TZ})",
            f"clocks in {EST}/{EDT}/{TZ}",
            f"stamp 9:30 {TZ})",
        ]
        for line in allowed:
            self.assertEqual(pl.scan_line(line, tickers, [], "a.py", ["ticker"]), [], line)
        self.assertEqual(pl.scan_line(f"buy {TZ} now", tickers, [], "a.py", ["ticker"]), ["ticker"])

    def test_python_et_alias_allowlist(self):
        tickers = [TZ]
        self.assertEqual(
            pl.scan_line(f"import xml.etree.ElementTree as {TZ}", tickers, [], "a.py", ["ticker"]),
            [],
        )
        self.assertEqual(
            pl.scan_line(f"{TZ} = ZoneInfo('America/New_York')", tickers, [], "a.py", ["ticker"]),
            [],
        )

    def test_brand_detection_and_false_substrings(self):
        with patch.object(pl, "BRAND_RES", (re.compile(r"(?<![A-Za-z0-9])nimbus ferry(?![A-Za-z0-9])", re.I),)):
            self.assertEqual(pl.scan_line("See Nimbus Ferry today", [], [], "a.py", ["brand"]), ["brand"])
            self.assertEqual(pl.scan_line("nimbusferry", [], [], "a.py", ["brand"]), [])
        # Built-in patterns: concatenated trade words must not match.
        self.assertFalse(pl.brand_hit("displacedBaselineTrades"))
        self.assertFalse(pl.brand_hit("https://www.thetradedesk.com/path"))
        self.assertFalse(pl.brand_hit("the-trade-desk lost value"))

    def test_universe_exempt_from_ticker_only(self):
        tickers = [FAKE_TICKER]
        self.assertEqual(
            pl.scan_line(f'"{FAKE_TICKER}"', tickers, [], "scripts/universe.json", ["ticker"]),
            [],
        )
        self.assertEqual(
            pl.scan_line(FAKE_NAME, tickers, [FAKE_NAME], "scripts/universe.json", ["personal"]),
            ["personal"],
        )

    def test_cruise_data_exempt_from_brand_only(self):
        fake_brand = re.compile(r"(?<![A-Za-z0-9])nimbus ferry(?![A-Za-z0-9])", re.I)
        paths = (
            "cruises/fleet.json",
            "cruises/positions.json",
            "cruises/canaveral-deals.json",
            "scripts/update-cruise-positions.py",
            "scripts/update-canaveral-deals.py",
            ".github/workflows/cruise-positions.yml",
        )
        with patch.object(pl, "BRAND_RES", (fake_brand,)):
            for path in paths:
                self.assertTrue(pl.brand_exempt(path), path)
                self.assertEqual(
                    pl.scan_line("See Nimbus Ferry today", [], [], path, ["brand"]),
                    [],
                    path,
                )
                self.assertEqual(
                    pl.scan_line(FAKE_NAME, [], [FAKE_NAME], path, ["personal"]),
                    ["personal"],
                    path,
                )
                self.assertEqual(
                    pl.scan_line(f"buy {FAKE_TICKER} today", [FAKE_TICKER], [], path, ["ticker"]),
                    ["ticker"],
                    path,
                )
            self.assertFalse(pl.brand_exempt("cruises/cruises.js"))
            self.assertEqual(
                pl.scan_line("See Nimbus Ferry today", [], [], "cruises/cruises.js", ["brand"]),
                ["brand"],
            )
            self.assertEqual(
                pl.scan_line("See Nimbus Ferry today", [], [], "README.md", ["brand"]),
                ["brand"],
            )

    def test_quotes_famous_author_allowlist_is_narrow(self):
        quote = "We are each other's harvest; we are each other's business."
        other = "A different line that still has " + FAKE_NAME
        with patch.dict(pl.PERSONAL_ALLOW_LINES, {"quotes.js": (re.compile(r"We are each other's harvest"),)}):
            self.assertEqual(
                pl.scan_line(quote + " " + FAKE_NAME, [], [FAKE_NAME], "quotes.js", ["personal"]),
                [],
            )
            self.assertEqual(
                pl.scan_line(other, [], [FAKE_NAME], "quotes.js", ["personal"]),
                ["personal"],
            )
            self.assertEqual(
                pl.scan_line(quote + " " + FAKE_NAME, [], [FAKE_NAME], "notes.md", ["personal"]),
                ["personal"],
            )


class DiffAndCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.base = init_repo(self.repo)
        self._root = patch.object(pl, "ROOT", str(self.repo))
        self._root.start()

    def tearDown(self):
        self._root.stop()
        self.tmp.cleanup()

    def commit_file(self, rel, text):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        git(self.repo, "add", rel)
        git(self.repo, "commit", "-m", "change")

    def run_lint(self, env):
        buf = StringIO()
        err = StringIO()
        merged = {
            "BASE_SHA": self.base,
            "SHADOW_EXCLUDE": FAKE_TICKER,
            "PRIVACY_TERMS": f"{FAKE_NAME},{FAKE_EMAIL}",
        }
        merged.update(env)
        with patch.dict(os.environ, merged, clear=False), patch("sys.stdout", buf), patch("sys.stderr", err):
            code = pl.run_pr(["ticker", "personal", "brand"])
        return code, buf.getvalue() + err.getvalue()

    def test_added_line_only_scanning(self):
        self.commit_file("notes.md", f"keep {FAKE_TICKER} on the old line\nnew line is clean\n")
        # First commit after base still contains the ticker on an added line.
        code, _out = self.run_lint({})
        self.assertEqual(code, 1)
        git(self.repo, "branch", "-M", "main")
        mid = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True).strip()
        path = self.repo / "notes.md"
        path.write_text(f"keep {FAKE_TICKER} on the old line\nnew line is clean\nplus one more clean line\n", encoding="utf-8")
        git(self.repo, "add", "notes.md")
        git(self.repo, "commit", "-m", "clean add")
        buf = StringIO()
        env = {
            "BASE_SHA": mid,
            "SHADOW_EXCLUDE": FAKE_TICKER,
            "PRIVACY_TERMS": FAKE_NAME,
        }
        with patch.dict(os.environ, env, clear=False), patch("sys.stdout", buf):
            code = pl.run_pr(["ticker", "personal", "brand"])
        self.assertEqual(code, 0, buf.getvalue())

    def test_removed_line_with_term_does_not_fail(self):
        self.commit_file("notes.md", f"secretish {FAKE_TICKER}\n")
        mid = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.repo, text=True).strip()
        (self.repo / "notes.md").write_text("cleaned\n", encoding="utf-8")
        git(self.repo, "add", "notes.md")
        git(self.repo, "commit", "-m", "remove")
        buf = StringIO()
        env = {"BASE_SHA": mid, "SHADOW_EXCLUDE": FAKE_TICKER, "PRIVACY_TERMS": FAKE_NAME}
        with patch.dict(os.environ, env, clear=False), patch("sys.stdout", buf):
            code = pl.run_pr(["ticker"])
        self.assertEqual(code, 0, buf.getvalue())

    def test_no_term_printed_in_output(self):
        self.commit_file("notes.md", f"{FAKE_TICKER} {FAKE_NAME} {FAKE_EMAIL}\n")
        code, out = self.run_lint({})
        self.assertEqual(code, 1)
        visible = public_output(out)
        self.assertNotIn(FAKE_TICKER, visible)
        self.assertNotIn(FAKE_NAME, visible)
        self.assertNotIn(FAKE_EMAIL, visible)
        self.assertIn("notes.md:1", visible)
        self.assertIn("ticker", visible)
        self.assertIn("personal", visible)

    def test_missing_privacy_terms_warns_and_skips(self):
        self.commit_file("notes.md", f"hello {FAKE_NAME}\n")
        code, out = self.run_lint({"PRIVACY_TERMS": ""})
        self.assertEqual(code, 0, out)
        visible = public_output(out)
        self.assertIn("::warning::", visible)
        self.assertIn("PRIVACY_TERMS missing or empty", visible)
        self.assertNotIn(FAKE_NAME, visible)

    def test_brand_on_added_line_fails_without_printing_term(self):
        self.commit_file("notes.md", "Visit Nimbus Ferry docks\n")
        with patch.object(pl, "BRAND_RES", (re.compile(r"(?<![A-Za-z0-9])nimbus ferry(?![A-Za-z0-9])", re.I),)):
            code, out = self.run_lint({})
        self.assertEqual(code, 1)
        visible = public_output(out)
        self.assertIn("brand", visible)
        self.assertNotIn("Nimbus Ferry", visible)
        self.assertNotIn(FAKE_BRAND, visible)


class ReportMode(unittest.TestCase):
    def test_report_prints_category_and_path_only(self):
        tmp = tempfile.TemporaryDirectory()
        repo = Path(tmp.name)
        try:
            init_repo(repo)
            (repo / "hold.md").write_text(f"{FAKE_TICKER}\n", encoding="utf-8")
            git(repo, "add", "hold.md")
            git(repo, "commit", "-m", "add")
            buf = StringIO()
            env = {"SHADOW_EXCLUDE": FAKE_TICKER, "PRIVACY_TERMS": ""}
            with patch.object(pl, "ROOT", str(repo)), patch.dict(os.environ, env, clear=False), patch("sys.stdout", buf):
                code = pl.run_report(["ticker"])
            out = buf.getvalue()
            visible = public_output(out)
            self.assertEqual(code, 0)
            self.assertIn("ticker", visible)
            self.assertIn("hold.md", visible)
            self.assertNotIn(FAKE_TICKER, visible)
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
