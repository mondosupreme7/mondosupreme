"""Tests for changed-asset bumps and consistency across pages, scripts, and sw.js."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OPS = os.path.join(REPO, "ops")


class AssetVersionGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ("check_asset_versions.py", "bump_asset_version.py"):
            self.write("ops/" + name, Path(OPS, name).read_text())
        self.write("hopline/hopline.js", "export const value = 1;\n")
        self.write("hopline/index.html", '<script type="module" src="hopline.js?v=7"></script>\n')
        self.write("local/local.css", "body{}\n")
        self.write("local/index.html", '<link rel="stylesheet" href="local.css?v=1">\n')
        self.write("arcade/breaker3d.js", "export const value = 1;\n")
        self.write("arcade/arcade.js", 'import("./breaker3d.js?v=6");\n')
        self.set_sw(7, 75)
        self.git("init", "-b", "main")
        self.git("config", "user.email", "ci@example.test")
        self.git("config", "user.name", "CI Fixture")
        self.commit("base")
        self.git("checkout", "-b", "pr")

    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def git(self, *args):
        result = subprocess.run(["git", *args], cwd=str(self.root),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                universal_newlines=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def commit(self, message="change"):
        self.git("add", ".")
        self.git("commit", "--allow-empty", "-m", message)

    def set_sw(self, hopline, cache):
        self.write("sw.js",
                   "var CACHE = 'mondo-shell-v%d';\n" % cache
                   + "var SHELL = [\n"
                   + "  '/hopline/hopline.js?v=%d'\n" % hopline
                   + "];\n")

    def change_hopline(self, page, sw):
        self.write("hopline/hopline.js", "export const value = 2;\n")
        self.write("hopline/index.html", '<script type="module" src="hopline.js?v=%s"></script>' % page)
        self.set_sw(sw, 76)

    def check(self, base=True):
        self.commit()
        args = [sys.executable, str(self.root / "ops" / "check_asset_versions.py")]
        if base:
            args += ["--base", "main"]
        return subprocess.run(args, cwd=str(self.root), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True)

    def assert_fails(self, result, text):
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(text, result.stdout)

    def assert_passes(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hopline_changed_sw_v8_page_v7_fails(self):
        self.change_hopline(page=7, sw=8)
        result = self.check()
        self.assert_fails(result, "hopline/index.html:1 loads hopline.js?v=7")
        self.assertIn("/hopline/hopline.js references (including sw.js SHELL and JS) differ", result.stdout)
        without_base = self.check(base=False)
        self.assert_fails(without_base, "v=7 on hopline/index.html:1")

    def test_changed_file_with_no_bump_fails(self):
        self.change_hopline(page=7, sw=7)
        result = self.check()
        self.assert_fails(result, "Changed CSS/JS files with references that were not bumped")
        self.assertIn("sw.js:3 loads /hopline/hopline.js?v=7", result.stdout)

    def test_changed_css_without_bump_fails(self):
        self.write("local/local.css", "body{color:red}")
        self.assert_fails(self.check(), "local/index.html:1 loads local.css?v=1")

    def test_changed_file_with_all_references_bumped_passes(self):
        self.change_hopline(page=8, sw=8)
        self.assert_passes(self.check())

    def test_changed_file_with_lower_version_fails(self):
        self.change_hopline(page=6, sw=6)
        self.assert_fails(self.check(), "loads hopline.js?v=6")

    def test_one_stale_reference_to_changed_file_fails(self):
        self.write("other/index.html", '<script src="../hopline/hopline.js?v=7"></script>')
        self.change_hopline(page=8, sw=8)
        self.assert_fails(self.check(), "other/index.html:1 loads ../hopline/hopline.js?v=7")

    def test_changed_dynamic_import_must_be_bumped(self):
        self.write("arcade/breaker3d.js", "export const value = 2;")
        self.assert_fails(self.check(), "arcade/arcade.js:1 loads ./breaker3d.js?v=6")
        self.write("arcade/arcade.js", 'import("./breaker3d.js?v=7");')
        self.set_sw(7, 76)
        self.assert_passes(self.check())

    def test_sw_precache_mismatch_without_base_fails(self):
        self.set_sw(8, 75)
        self.assert_fails(self.check(base=False), "v=8 on sw.js:3")

    def test_js_and_page_references_disagree_fails(self):
        self.write("arcade/index.html", '<script src="breaker3d.js?v=5"></script>')
        self.assert_fails(self.check(base=False), "/arcade/breaker3d.js references")

    def test_same_named_files_in_different_folders_are_independent(self):
        self.write("other/hopline.js", "export const value = 1;")
        self.write("other/index.html", '<script src="hopline.js?v=2"></script>')
        self.assert_passes(self.check(base=False))

    def test_unchanged_and_deleted_files_need_no_bump(self):
        self.write("notes.txt", "unrelated")
        self.assert_passes(self.check())
        self.write("local/index.html", "")
        (self.root / "local" / "local.css").unlink()
        self.assert_passes(self.check())

    def test_new_versioned_file_passes(self):
        self.write("new.js", "window.value = 1;")
        self.write("new.html", '<script src="/new.js?v=1"></script>')
        self.assert_passes(self.check())

    def test_bump_full_path_updates_relative_page_and_sw(self):
        self.write("hopline/hopline.js", "export const value = 2;")
        result = subprocess.run(
            [sys.executable, str(self.root / "ops" / "bump_asset_version.py"), "hopline/hopline.js"],
            cwd=str(self.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            universal_newlines=True)
        self.assert_passes(result)
        self.assertIn("hopline.js?v=8", (self.root / "hopline/index.html").read_text())
        self.assertIn("/hopline/hopline.js?v=8", (self.root / "sw.js").read_text())
        self.assert_passes(self.check())


if __name__ == "__main__":
    unittest.main()
