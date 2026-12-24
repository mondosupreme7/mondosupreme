#!/usr/bin/env python3
"""commit_and_push.sh against a dirty tree and a diverged remote. No network."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "commit_and_push.sh"


def run(cmd, cwd, check=True, env=None):
    merged = os.environ.copy()
    if env:
        merged.update(env)
    result = subprocess.run(
        cmd,
        cwd=cwd,
        check=False,
        text=True,
        capture_output=True,
        env=merged,
    )
    if check and result.returncode != 0:
        raise AssertionError(
            f"{cmd} failed ({result.returncode})\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def git(cwd, *args, check=True):
    return run(["git", *args], cwd, check=check)


def set_identity(cwd, name, email):
    git(cwd, "config", "user.name", name)
    git(cwd, "config", "user.email", email)


class CommitAndPushTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.origin = self.base / "origin.git"
        self.seed = self.base / "seed"
        self.work = self.base / "work"
        git(self.base, "init", "--bare", str(self.origin))
        git(self.base, "clone", str(self.origin), str(self.seed))
        git(self.seed, "checkout", "-b", "main")
        set_identity(self.seed, "seed", "seed@example.com")
        (self.seed / "output.json").write_text('{"v": 1}\n', encoding="utf-8")
        (self.seed / "unrelated.txt").write_text("clean\n", encoding="utf-8")
        git(self.seed, "add", "output.json", "unrelated.txt")
        git(self.seed, "commit", "-m", "seed")
        git(self.seed, "push", "-u", "origin", "main")
        git(self.base, "clone", "--branch", "main", str(self.origin), str(self.work))
        set_identity(self.work, "test", "test@example.com")

    def tearDown(self):
        self.tmp.cleanup()

    def diverge_remote(self, path, text, message):
        other = self.base / "other"
        if other.exists():
            git(other, "pull", "origin", "main")
        else:
            git(self.base, "clone", "--branch", "main", str(self.origin), str(other))
            set_identity(other, "other", "other@example.com")
        target = other / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        git(other, "add", path)
        git(other, "commit", "-m", message)
        git(other, "push", "origin", "main")

    def invoke(self, message="Update job output [skip ci]", unchanged="unchanged"):
        env = {"GITHUB_OUTPUT": str(self.work / "github_output.txt")}
        return run(
            ["bash", str(SCRIPT), message, unchanged],
            self.work,
            check=False,
            env=env,
        )

    def test_nothing_staged_exits_zero(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("unchanged", result.stdout)
        output = (self.work / "github_output.txt").read_text(encoding="utf-8")
        self.assertIn("changed=false", output)

    def test_dirty_tree_and_diverged_remote_succeeds(self):
        self.diverge_remote("remote.txt", "from remote\n", "remote only")
        (self.work / "output.json").write_text('{"v": 2}\n', encoding="utf-8")
        (self.work / "unrelated.txt").write_text("dirty leftover\n", encoding="utf-8")
        git(self.work, "add", "output.json")
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        git(self.work, "fetch", "origin", "main")
        remote_output = git(self.work, "show", "origin/main:output.json").stdout
        self.assertEqual(remote_output, '{"v": 2}\n')
        remote_unrelated = git(self.work, "show", "origin/main:unrelated.txt").stdout
        self.assertEqual(remote_unrelated, "clean\n")
        log = git(self.work, "log", "-1", "--format=%s", "origin/main").stdout.strip()
        self.assertEqual(log, "Update job output [skip ci]")
        self.assertEqual((self.work / "unrelated.txt").read_text(encoding="utf-8"), "dirty leftover\n")
        output = (self.work / "github_output.txt").read_text(encoding="utf-8")
        self.assertIn("changed=true", output)

    def test_conflict_resets_and_reapplies_job_output(self):
        self.diverge_remote("output.json", '{"v": "remote"}\n', "remote output")
        (self.work / "output.json").write_text('{"v": "job"}\n', encoding="utf-8")
        (self.work / "unrelated.txt").write_text("dirty leftover\n", encoding="utf-8")
        git(self.work, "add", "output.json")
        result = self.invoke("Refresh stock quotes")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("re-applying this job's outputs", result.stdout)
        git(self.work, "fetch", "origin", "main")
        remote_output = git(self.work, "show", "origin/main:output.json").stdout
        self.assertEqual(remote_output, '{"v": "job"}\n')
        log = git(self.work, "log", "-1", "--format=%s", "origin/main").stdout.strip()
        self.assertEqual(log, "Refresh stock quotes")

    def test_workflows_call_the_shared_script(self):
        expected = {
            ".github/workflows/day-trade.yml": 'scripts/commit_and_push.sh "Update paper day-trade book [skip ci]"',
            ".github/workflows/stock-screener.yml": 'scripts/commit_and_push.sh "Update oversold stock screener"',
            ".github/workflows/stock-quote-refresh.yml": 'scripts/commit_and_push.sh "Refresh stock quotes"',
        }
        for path, needle in expected.items():
            text = (ROOT / path).read_text(encoding="utf-8")
            self.assertIn(needle, text, path)
            self.assertNotIn("git pull --rebase origin main", text, path)


if __name__ == "__main__":
    unittest.main()
