"""Tests for ops/bump_asset_version.py. Fixture repos only, no network."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OPS = os.path.join(REPO, "ops")
sys.path.insert(0, OPS)
import bump_asset_version as bump  # noqa: E402
import check_asset_versions as checker  # noqa: E402

SW = """var CACHE = 'mondo-shell-v9';
var SHELL = [
  '/',
  '/shell.css?v=30',
  '/shell.js?v=39',
  '/local.css?v=1'
];
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class Matching(unittest.TestCase):
    def test_path_prefixes(self):
        for url in (
            "/shell.js?v=38",
            "../shell.js?v=38",
            "shell.js?v=38",
            "./shell.js?v=38",
            "../../shell.js?v=38",
        ):
            parsed = bump.parse_ref(url)
            self.assertIsNotNone(parsed, url)
            self.assertTrue(bump.path_matches_asset(parsed[0], "shell.js"), url)

    def test_checker_skips_and_version_text(self):
        self.assertIsNone(bump.parse_ref("https://cdn.example/shell.js?v=1"))
        self.assertIsNone(bump.parse_ref("//cdn.example/shell.js?v=1"))
        self.assertIsNone(checker.split_asset("https://cdn.example/shell.js?v=1"))
        self.assertEqual(bump.parse_ref("/shell.js?v=38&x=1"), ("/shell.js", "38"))
        self.assertEqual(checker.split_asset("/shell.js?v=38"), ("/shell.js", "38"))

    def test_similar_name_is_not_a_match(self):
        parsed = bump.parse_ref("/notshell.js?v=1")
        self.assertFalse(bump.path_matches_asset(parsed[0], "shell.js"))

    def test_cruises_exclude_matches_checker(self):
        self.assertTrue(checker.is_cruises("cruises/index.html"))
        self.assertTrue(bump.is_excluded("cruises/index.html", ["cruises"]))
        self.assertFalse(bump.is_excluded("index.html", ["cruises"]))
        self.assertFalse(checker.is_cruises("index.html"))


class FixtureBump(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        write(self.root / "ops" / "bump_asset_version.py", Path(OPS, "bump_asset_version.py").read_text())
        write(self.root / "ops" / "check_asset_versions.py", Path(OPS, "check_asset_versions.py").read_text())
        write(self.root / "sw.js", SW)
        write(self.root / "shell.js", "window.SHELL = 1;\n")
        write(self.root / "shell.css", "body{}\n")
        write(self.root / "local.css", "x{}\n")
        write(self.root / "index.html",
              '<html><body><link rel="stylesheet" href="/shell.css?v=30">'
              '<script src="/shell.js?v=39"></script>'
              '<script src="notshell.js?v=1"></script></body></html>\n')
        write(self.root / "stocks" / "paper" / "index.html",
              '<html><body><link rel="stylesheet" href="/shell.css?v=30">'
              '<link rel="stylesheet" href="../../shell.css?v=30">'
              '<script src="../../shell.js?v=39"></script></body></html>\n')
        write(self.root / "nested" / "index.html",
              '<html><body><script src="shell.js?v=39"></script>'
              '<script src="./shell.js?v=39"></script></body></html>\n')
        write(self.root / "cruises" / "index.html",
              '<html><body><link rel="stylesheet" href="/shell.css?v=26">'
              '<script src="/shell.js?v=37"></script></body></html>\n')
        write(self.root / "page.css", "/* /shell.js?v=1 */\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_bump(self, *args):
        script = self.root / "ops" / "bump_asset_version.py"
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd=str(self.root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )

    def test_default_bumps_to_max_plus_one_and_updates_shell(self):
        before_asset = (self.root / "shell.js").read_text()
        result = self.run_bump("shell.js")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("index.html", result.stdout.splitlines())
        self.assertIn("stocks/paper/index.html", result.stdout.splitlines())
        self.assertIn("nested/index.html", result.stdout.splitlines())
        self.assertIn("cruises/index.html", result.stdout.splitlines())
        self.assertIn("sw.js", result.stdout.splitlines())
        self.assertIn("/shell.js?v=40", (self.root / "index.html").read_text())
        self.assertIn("../../shell.js?v=40", (self.root / "stocks" / "paper" / "index.html").read_text())
        nested = (self.root / "nested" / "index.html").read_text()
        self.assertIn('src="shell.js?v=40"', nested)
        self.assertIn('src="./shell.js?v=40"', nested)
        self.assertIn("/shell.js?v=40", (self.root / "cruises" / "index.html").read_text())
        self.assertIn("notshell.js?v=1", (self.root / "index.html").read_text())
        sw = (self.root / "sw.js").read_text()
        self.assertIn("/shell.js?v=40", sw)
        self.assertIn("mondo-shell-v10", sw)
        self.assertEqual((self.root / "shell.js").read_text(), before_asset)
        self.assertIn("Asset versions match", result.stdout)

    def test_to_and_exclude_cruises(self):
        result = self.run_bump("shell.js", "--to", "41", "--exclude", "cruises/")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("cruises/index.html", result.stdout.splitlines())
        self.assertIn("/shell.js?v=37", (self.root / "cruises" / "index.html").read_text())
        self.assertIn("/shell.js?v=41", (self.root / "index.html").read_text())
        self.assertIn("/shell.js?v=41", (self.root / "sw.js").read_text())
        self.assertIn("info (cruises pinned, ignored):", result.stdout)
        self.assertIn("cruises/index.html loads /shell.js?v=37; sw.js SHELL has /shell.js?v=41", result.stdout)

    def test_dry_run_writes_nothing(self):
        before = {
            path: path.read_text()
            for path in self.root.rglob("*")
            if path.is_file()
        }
        result = self.run_bump("shell.js", "--exclude", "cruises/", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("index.html", result.stdout.splitlines())
        self.assertIn("sw.js", result.stdout.splitlines())
        for path, text in before.items():
            self.assertEqual(path.read_text(), text, str(path))

    def test_asset_missing_from_shell_leaves_sw_alone(self):
        write(self.root / "solo.js", "ok\n")
        write(self.root / "solo.html",
              '<html><body><script src="/solo.js?v=3"></script></body></html>\n')
        before_sw = (self.root / "sw.js").read_text()
        result = self.run_bump("solo.js")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("/solo.js?v=4", (self.root / "solo.html").read_text())
        self.assertEqual((self.root / "sw.js").read_text(), before_sw)
        self.assertNotIn("sw.js", result.stdout.splitlines())

    def test_does_not_write_outside_repo(self):
        outside = Path(tempfile.mkdtemp())
        try:
            target = outside / "escape.js"
            target.write_text('/* /shell.js?v=39 */\n', encoding="utf-8")
            link = self.root / "escape.js"
            os.symlink(str(target), str(link))
            result = self.run_bump("shell.js", "--to", "42", "--exclude", "cruises/")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(target.read_text(), '/* /shell.js?v=39 */\n')
            self.assertNotIn("escape.js", result.stdout.splitlines())
        finally:
            shutil.rmtree(outside)

    def test_checker_failure_is_nonzero(self):
        write(self.root / "ops" / "check_asset_versions.py",
              "import sys\nprint('forced fail')\nsys.exit(1)\n")
        result = self.run_bump("shell.js", "--to", "40", "--exclude", "cruises/")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("forced fail", result.stdout)

    def test_css_reference_is_updated(self):
        result = self.run_bump("shell.js", "--to", "40", "--exclude", "cruises/")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("/shell.js?v=40", (self.root / "page.css").read_text())


class LiveDryRun(unittest.TestCase):
    def test_repo_dry_run_exclude_cruises(self):
        result = subprocess.run(
            [sys.executable, os.path.join(OPS, "bump_asset_version.py"),
             "shell.js", "--exclude", "cruises/", "--dry-run"],
            cwd=REPO,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        self.assertIn("index.html", lines)
        self.assertIn("sw.js", lines)
        self.assertNotIn("cruises/index.html", lines)
        self.assertIn("info (cruises pinned, ignored):", result.stdout)


if __name__ == "__main__":
    unittest.main()
