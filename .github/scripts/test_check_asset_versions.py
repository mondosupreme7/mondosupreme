"""Tests for ops/check_asset_versions.py --base. Fixture git repos only."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OPS = os.path.join(REPO, "ops")
sys.path.insert(0, OPS)
import check_asset_versions as checker  # noqa: E402

SW = """var CACHE = 'mondo-shell-v11';
var SHELL = [
  '/',
  '/shell.css?v=30',
  '/shell.js?v=39'
];
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class CacheBumpGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        write(self.root / "ops" / "check_asset_versions.py",
              Path(OPS, "check_asset_versions.py").read_text())
        write(self.root / "sw.js", SW)
        write(self.root / "shell.js", "window.SHELL = 1;\n")
        write(self.root / "shell.css", "body{}\n")
        write(self.root / "index.html",
              '<html><body><link rel="stylesheet" href="/shell.css?v=30">'
              '<script src="/shell.js?v=39"></script></body></html>\n')
        write(self.root / "notes.txt", "base\n")
        self.git("init", "-b", "main")
        self.git("config", "user.email", "ci@example.test")
        self.git("config", "user.name", "CI Fixture")
        self.git("add", ".")
        self.git("commit", "-m", "base")
        self.git("checkout", "-b", "pr")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        result = subprocess.run(
            ["git", *args],
            cwd=str(self.root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def commit_all(self, message):
        self.git("add", ".")
        self.git("commit", "-m", message)

    def run_check(self, *args):
        script = self.root / "ops" / "check_asset_versions.py"
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd=str(self.root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )

    def test_no_base_keeps_page_check_only(self):
        write(self.root / "shell.js", "window.SHELL = 2;\n")
        self.commit_all("change shell without cache bump")
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Asset versions match", result.stdout)
        self.assertNotIn("CACHE bump check", result.stdout)

    def test_shell_asset_changed_without_cache_bump_fails(self):
        write(self.root / "shell.js", "window.SHELL = 2;\n")
        self.commit_all("change shell.js")
        result = self.run_check("--base", "main")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("changed SHELL files: shell.js", result.stdout)
        self.assertIn("main CACHE: mondo-shell-v11", result.stdout)
        self.assertIn("PR CACHE: mondo-shell-v11", result.stdout)
        self.assertIn("python3 ops/bump_asset_version.py", result.stdout)
        self.assertIn("bump CACHE to v12", result.stdout)

    def test_bump_equal_to_main_fails(self):
        self.git("checkout", "main")
        write(self.root / "sw.js", SW.replace("mondo-shell-v11", "mondo-shell-v12"))
        self.commit_all("main bumps cache to v12")
        self.git("checkout", "pr")
        self.git("merge", "main", "-m", "merge main")
        write(self.root / "shell.js", "window.SHELL = 2;\n")
        self.commit_all("shell change with cache equal to main")
        result = self.run_check("--base", "main")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("changed SHELL files: shell.js", result.stdout)
        self.assertIn("main CACHE: mondo-shell-v12", result.stdout)
        self.assertIn("PR CACHE: mondo-shell-v12", result.stdout)
        self.assertIn("bump CACHE to v13", result.stdout)

    def test_bump_greater_than_main_passes(self):
        write(self.root / "shell.js", "window.SHELL = 2;\n")
        write(self.root / "index.html", (self.root / "index.html").read_text().replace("shell.js?v=39", "shell.js?v=40"))
        write(self.root / "sw.js", SW.replace("mondo-shell-v11", "mondo-shell-v12").replace("shell.js?v=39", "shell.js?v=40"))
        self.commit_all("bump cache past main")
        result = self.run_check("--base", "main")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PR CACHE mondo-shell-v12 is greater than main CACHE mondo-shell-v11",
                      result.stdout)

    def test_no_shell_change_passes(self):
        write(self.root / "notes.txt", "unrelated\n")
        self.commit_all("docs only")
        result = self.run_check("--base", "main")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no SHELL files or ?v= keys changed", result.stdout)

    def test_sw_js_changed_with_same_cache_fails(self):
        write(self.root / "sw.js", SW + "/* cache name only */\n")
        self.commit_all("edit sw.js without bumping CACHE")
        result = self.run_check("--base", "main")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("sw.js changed against main", result.stdout)
        self.assertIn("CACHE must be strictly greater", result.stdout)
        self.assertIn("main CACHE: mondo-shell-v11", result.stdout)
        self.assertIn("PR CACHE: mondo-shell-v11", result.stdout)
        self.assertIn("equal to main CACHE", result.stdout)
        self.assertIn("bump CACHE to v12", result.stdout)

    def test_sw_js_changed_with_higher_cache_passes(self):
        write(self.root / "sw.js", SW.replace("mondo-shell-v11", "mondo-shell-v12")
              + "/* bumped with the file change */\n")
        self.commit_all("edit sw.js and bump CACHE")
        result = self.run_check("--base", "main")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PR CACHE mondo-shell-v12 is greater than main CACHE mondo-shell-v11",
                      result.stdout)

    def test_sw_js_changed_with_lower_cache_fails(self):
        write(self.root / "sw.js", SW.replace("mondo-shell-v11", "mondo-shell-v10"))
        self.commit_all("edit sw.js and lower CACHE")
        result = self.run_check("--base", "main")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("sw.js changed against main", result.stdout)
        self.assertIn("PR CACHE mondo-shell-v10 is behind main CACHE mondo-shell-v11",
                      result.stdout)
        self.assertIn("bump CACHE to v12", result.stdout)

    def test_main_moved_ahead_after_branch_cut_fails(self):
        write(self.root / "shell.js", "window.SHELL = 2;\n")
        write(self.root / "sw.js", SW.replace("mondo-shell-v11", "mondo-shell-v12"))
        self.commit_all("pr bumps to v12")
        self.git("checkout", "main")
        write(self.root / "shell.css", "body{color:black}\n")
        write(self.root / "sw.js", SW.replace("mondo-shell-v11", "mondo-shell-v12"))
        self.commit_all("main also bumps to v12")
        self.git("checkout", "pr")
        result = self.run_check("--base", "main")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("changed SHELL files: shell.js", result.stdout)
        self.assertIn("main CACHE: mondo-shell-v12", result.stdout)
        self.assertIn("PR CACHE: mondo-shell-v12", result.stdout)
        self.assertIn("bump CACHE to v13", result.stdout)

    def test_html_shell_key_change_without_bump_fails(self):
        write(self.root / "index.html",
              '<html><body><link rel="stylesheet" href="/shell.css?v=30">'
              '<script src="/shell.js?v=40"></script></body></html>\n')
        write(self.root / "sw.js", SW.replace("/shell.js?v=39", "/shell.js?v=40"))
        self.commit_all("html and shell key change")
        result = self.run_check("--base", "main")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("changed ?v= keys:", result.stdout)
        self.assertIn("/shell.js?v=39 -> /shell.js?v=40", result.stdout)

    def test_missing_base_passes_with_message(self):
        write(self.root / "shell.js", "window.SHELL = 2;\n")
        self.commit_all("change shell.js")
        result = self.run_check("--base", "origin/main")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("base origin/main is missing", result.stdout)

    def test_no_changes_passes_with_message(self):
        result = self.run_check("--base", "main")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no changes against main", result.stdout)


class LiveNoBase(unittest.TestCase):
    def test_repo_without_base_still_passes(self):
        result = subprocess.run(
            [sys.executable, os.path.join(OPS, "check_asset_versions.py")],
            cwd=REPO,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Asset versions match", result.stdout)

    def test_parse_cache_version(self):
        self.assertEqual(checker.parse_cache_version("var CACHE = 'mondo-shell-v13';"), 13)
        self.assertIsNone(checker.parse_cache_version("var CACHE = 'other';"))


class SharedAssetVersions(unittest.TestCase):
    """Same local CSS/JS asset must use one ?v= value on every page."""

    setUp = CacheBumpGuard.setUp
    tearDown = CacheBumpGuard.tearDown
    git = CacheBumpGuard.git
    run_check = CacheBumpGuard.run_check

    def page(self, *tags):
        return "<html><head>" + "".join(tags) + "</head><body></body></html>\n"

    def test_consistent_versions_pass(self):
        write(self.root / "paper.js", "")
        write(self.root / "stocks" / "index.html",
              self.page('<script src="paper/paper.js?v=26"></script>'))
        write(self.root / "stocks" / "paper" / "index.html",
              self.page('<script src="paper.js?v=26"></script>'))
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_relative_paths_resolve_to_same_asset(self):
        write(self.root / "stocks" / "index.html",
              self.page('<script src="paper/paper.js?v=25"></script>'))
        write(self.root / "stocks" / "challenge" / "index.html",
              self.page('<script src="../paper/paper.js?v=25"></script>'))
        write(self.root / "stocks" / "paper" / "index.html",
              self.page('<script src="paper.js?v=26"></script>'))
        result = self.run_check()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("/stocks/paper/paper.js versions differ", result.stdout)
        self.assertIn("v=25 on stocks/challenge/index.html:1, stocks/index.html:1",
                      result.stdout)
        self.assertIn("v=26 on stocks/paper/index.html:1", result.stdout)

    def test_same_relative_name_in_other_folder_is_a_different_asset(self):
        write(self.root / "a" / "index.html",
              self.page('<script src="app.js?v=1"></script>'))
        write(self.root / "b" / "index.html",
              self.page('<script src="app.js?v=2"></script>'))
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_missing_version_counts_as_mismatch(self):
        write(self.root / "one" / "index.html",
              self.page('<link rel="stylesheet" href="/coast.css?v=6">'))
        write(self.root / "two" / "index.html",
              self.page('<link rel="stylesheet" href="/coast.css">'))
        result = self.run_check()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("/coast.css versions differ: v=6 on one/index.html:1; "
                      "no ?v= on two/index.html:1", result.stdout)

    def test_external_and_non_css_js_refs_are_ignored(self):
        write(self.root / "one" / "index.html", self.page(
            '<script src="https://example.test/x.js?v=1"></script>',
            '<link rel="manifest" href="/manifest.json?v=1">'))
        write(self.root / "two" / "index.html", self.page(
            '<script src="https://example.test/x.js?v=9"></script>',
            '<link rel="manifest" href="/manifest.json?v=2">'))
        result = self.run_check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_resolve_page_asset(self):
        self.assertEqual(
            checker.resolve_page_asset("stocks/challenge/index.html",
                                       "../paper/paper.js?v=25"),
            ("/stocks/paper/paper.js", "25"))
        self.assertEqual(
            checker.resolve_page_asset("index.html", "./retro.css?v=9#x"),
            ("/retro.css", "9"))
        self.assertIsNone(
            checker.resolve_page_asset("index.html", "//cdn.example.test/a.js?v=1"))


if __name__ == "__main__":
    unittest.main()
