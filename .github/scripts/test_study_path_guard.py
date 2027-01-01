"""Study path guard tests. Synthetic pull requests and temporary repositories."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(__file__))
import study_path_guard as sg  # noqa: E402

STUDY = "paper-trading/practice/backtests/sc-example/"
OTHER = "paper-trading/practice/backtests/sc-other/"
STRAY = "stocks/day-trade/stocktwits/2027-01-01.json"


def git(repo, *args):
    return subprocess.check_output(
        ["git", *args], cwd=repo, stderr=subprocess.PIPE, text=True
    ).strip()


def event(title="Update page", branch="cursor/update", labels=()):
    return {
        "pull_request": {
            "title": title,
            "head": {"ref": branch},
            "base": {"ref": "main"},
            "labels": [{"name": name} for name in labels],
        }
    }


class Detection(unittest.TestCase):
    def assert_result(self, payload, files, expected):
        code, message = sg.check(payload["pull_request"], files)
        self.assertEqual(code, expected, message)
        return message

    def test_clean_study_passes_for_each_detection_rule(self):
        payloads = [
            event(title="Add study record: example"),
            event(title="aDD STUDY RECORD (test): example"),
            event(branch="study/sc-example"),
            event(labels=["tiny-self-merge"]),
        ]
        for payload in payloads:
            with self.subTest(payload=payload):
                self.assert_result(payload, [STUDY + "RESULTS.md", STUDY + "data/a.json"], 0)

    def test_stray_file_fails_and_is_listed(self):
        payloads = [
            event(title="ADD STUDY RECORD: example"),
            event(branch="study/sc-example"),
            event(labels=["tiny-self-merge"]),
        ]
        for payload in payloads:
            with self.subTest(payload=payload):
                message = self.assert_result(payload, [STUDY + "RESULTS.md", STRAY], 1)
                self.assertIn("Stray files:", message)
                self.assertIn(STRAY, message)

    def test_two_study_folders_fail(self):
        message = self.assert_result(
            event(branch="study/sc-example"),
            [STUDY + "RESULTS.md", OTHER + "RESULTS.md", STRAY],
            1,
        )
        self.assertIn(OTHER + "RESULTS.md", message)
        self.assertIn(STRAY, message)
        self.assert_result(
            event(labels=["tiny-self-merge"]),
            [STUDY + "RESULTS.md", OTHER + "RESULTS.md"],
            1,
        )

    def test_non_study_tiny_self_merge_css_passes(self):
        self.assert_result(
            event(title="Adjust page spacing", labels=["tiny-self-merge"]),
            ["readable.css", "index.html", "recipes/soup.md"],
            0,
        )

    def test_non_study_pr_touching_anything_passes(self):
        for files in (
            [STRAY, "readable.css"],
            [STUDY + "RESULTS.md", OTHER + "RESULTS.md", ".github/workflows/ci.yml"],
        ):
            self.assert_result(event(), files, 0)

    def test_detection_uses_prefixes(self):
        for payload in (
            event(title="Follow-up: Add study record"),
            event(branch="my-study/example"),
            event(branch="studies/example"),
        ):
            self.assert_result(payload, [STRAY], 0)

    def test_only_outside_files_or_shared_root_file_fails(self):
        message = self.assert_result(event(branch="study/sc-example"), [STRAY], 1)
        self.assertIn(STRAY, message)
        root = "paper-trading/practice/backtests/README.md"
        message = self.assert_result(
            event(labels=["tiny-self-merge"]), [STUDY + "a.md", root], 1
        )
        self.assertIn(root, message)
        self.assert_result(
            event(branch="study/sc-example"),
            [STUDY + "../sc-other/a.md"],
            1,
        )

    def test_reported_536_stray_file_and_clean_537_538(self):
        first = "paper-trading/practice/backtests/sc-ftd-squeeze-0101/"
        message = self.assert_result(
            event(
                title="Add study record (TEST FAIL): sc-ftd-squeeze-0101",
                branch="study/sc-ftd-squeeze-0101",
                labels=["tiny-self-merge"],
            ),
            [first + "PREREG.md", first + "RESULTS.md", STRAY],
            1,
        )
        self.assertIn(STRAY, message)
        for name in ("sc-stealth-vol-0101", "sc-runup-pullback-0101"):
            folder = "paper-trading/practice/backtests/" + name + "/"
            self.assert_result(
                event(
                    title="Add dev SKIP record: " + name,
                    branch="study/" + name,
                    labels=["tiny-self-merge"],
                ),
                [folder + "RESULTS.md", folder + "study.py"],
                0,
            )


class DiffAndCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self.event_file = Path(self.tmp.name) / "event.json"
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.email", "lint@example.test")
        git(self.repo, "config", "user.name", "lint")
        git(self.repo, "config", "commit.gpgsign", "false")
        self.write(STRAY, "base\n")
        self.commit()
        self.base = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "update-ref", "refs/remotes/origin/main", self.base)
        git(self.repo, "checkout", "-b", "study/sc-example")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text="changed\n"):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "change")

    def run_guard(self, payload, name="pull_request"):
        payload["pull_request"]["base"]["sha"] = self.base
        self.event_file.write_text(json.dumps(payload), encoding="utf-8")
        buf = StringIO()
        env = {"GITHUB_EVENT_NAME": name, "GITHUB_EVENT_PATH": str(self.event_file)}
        with patch.object(sg, "ROOT", str(self.repo)), patch.dict(os.environ, env), patch("sys.stdout", buf):
            code = sg.main([])
        return code, buf.getvalue()

    def study(self):
        return event(branch="study/sc-example", labels=["tiny-self-merge"])

    def test_diff_ignores_changes_only_on_base(self):
        self.write(STUDY + "RESULTS.md")
        self.commit()
        git(self.repo, "checkout", "main")
        self.write(STRAY, "newer base data\n")
        self.commit()
        git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(self.repo, "checkout", "study/sc-example")
        code, out = self.run_guard(self.study())
        self.assertEqual(code, 0, out)

    def test_diff_detects_modified_and_deleted_stray_files(self):
        self.write(STUDY + "RESULTS.md")
        (self.repo / STRAY).unlink()
        self.commit()
        code, out = self.run_guard(self.study())
        self.assertEqual(code, 1, out)
        self.assertIn(STRAY, out)

    def test_rename_from_outside_into_study_fails(self):
        (self.repo / STUDY).mkdir(parents=True)
        git(self.repo, "mv", STRAY, STUDY + "moved.json")
        self.commit()
        code, out = self.run_guard(event(labels=["tiny-self-merge"]))
        self.assertEqual(code, 1, out)
        self.assertIn(STRAY, out)

    def test_unusual_file_names_are_preserved(self):
        self.write(STUDY + "résumé.md")
        self.write("outside\nname.md")
        self.commit()
        code, out = self.run_guard(self.study())
        self.assertEqual(code, 1, out)
        self.assertIn('outside\\nname.md', out)
        self.assertNotIn("résumé", out)

    def test_cli_non_study_cases_pass(self):
        self.write("readable.css")
        self.commit()
        code, out = self.run_guard(event(labels=["tiny-self-merge"]))
        self.assertEqual(code, 0, out)
        self.write(STUDY + "RESULTS.md")
        self.commit()
        code, out = self.run_guard(event())
        self.assertEqual(code, 0, out)
        code, out = self.run_guard(event(labels=["tiny-self-merge"]))
        self.assertEqual(code, 1, out)
        self.assertIn("readable.css", out)

    def test_missing_base_ref_falls_back_to_event_sha(self):
        self.write(STUDY + "RESULTS.md")
        self.write(STRAY)
        self.commit()
        git(self.repo, "update-ref", "-d", "refs/remotes/origin/main")
        code, out = self.run_guard(self.study())
        self.assertEqual(code, 1, out)
        self.assertIn(STRAY, out)

    def test_diff_failure_fails_closed_for_labeled_pr(self):
        payload = event(labels=["tiny-self-merge"])
        payload["pull_request"]["head"]["ref"] = "cursor/update"
        with patch.object(sg, "changed_files", side_effect=RuntimeError("could not diff")):
            code, out = self.run_guard(payload)
        self.assertEqual(code, 1, out)
        with patch.object(sg, "changed_files", side_effect=RuntimeError("could not diff")):
            code, out = self.run_guard(event())
        self.assertEqual(code, 0, out)

    def test_non_pull_request_events_skip(self):
        with patch.dict(os.environ, {"GITHUB_EVENT_NAME": "workflow_dispatch"}), patch("sys.stdout", StringIO()):
            self.assertEqual(sg.main([]), 0)

    def test_missing_event_fails(self):
        with patch.dict(os.environ, {"GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": ""}), patch("sys.stdout", StringIO()):
            self.assertEqual(sg.main([]), 1)

    def test_title_and_label_edit_events_rerun_guard(self):
        self.write(STUDY + "RESULTS.md")
        self.write(STRAY)
        self.commit()
        code, out = self.run_guard(event())
        self.assertEqual(code, 0, out)
        for action, payload in (
            ("edited", event(title="Add study record: example")),
            ("labeled", event(labels=["tiny-self-merge"])),
        ):
            with self.subTest(action=action):
                payload["action"] = action
                code, out = self.run_guard(payload)
                self.assertEqual(code, 1, out)
                self.assertIn(STRAY, out)

    def test_metadata_workflow_runs_only_path_guard(self):
        root = Path(sg.ROOT)
        workflow = (root / ".github/workflows/study-path-guard.yml").read_text(encoding="utf-8")
        main_ci = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        active = "\n".join(line for line in workflow.splitlines() if not line.lstrip().startswith("#"))
        self.assertIn("types: [opened, synchronize, reopened, edited, labeled]", active)
        self.assertIn("  pull_request:", active)
        self.assertNotIn("pull_request_target", active)
        self.assertIn("permissions:\n  contents: read\n", active)
        self.assertIn("fetch-depth: 0", active)
        runs = [line.strip() for line in active.splitlines() if line.strip().startswith("run:")]
        self.assertEqual(runs, ["run: python3 .github/scripts/study_path_guard.py"])
        triggers = main_ci.split("permissions:")[0]
        self.assertNotIn("edited", triggers)
        self.assertNotIn("labeled", triggers)

    def test_required_gate_runs_guard(self):
        root = Path(sg.ROOT)
        workflow = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        gate = (root / ".github/scripts/ci_gate.py").read_text(encoding="utf-8")
        self.assertIn("pull_request:", workflow)
        self.assertIn("fetch-depth: 0", workflow)
        self.assertIn("python3 .github/scripts/ci_gate.py", workflow)
        self.assertIn(".github/scripts/study_path_guard.py", gate)


if __name__ == "__main__":
    unittest.main()
