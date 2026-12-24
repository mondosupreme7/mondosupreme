import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import auto_merge as am  # noqa: E402


class Guards(unittest.TestCase):
    def test_protected_paths(self):
        for path in (
            "scripts/swing-params.json",
            "stocks/day-trade/engine/rules.md",
            "RULES.md",
            ".github/workflows/pages.yml",
            "ops/automation.yaml",
            "workers/cron-dispatch/index.js",
            "stocks/.rerun/day-trade",
            "cinderwell/sim.js",
            "arcade/arcade.js",
            "mondo-juice.js",
            "hopline/hopline.js",
            "vendor/three/r170/three.module.min.js",
            "paper-trading/engine.py",
            "stocks/day-trade/engine/scripts/intraday_step.py",
            "scripts/paper_guardrails.py",
            "scripts/update-oversold-stocks.py",
        ):
            self.assertIsNotNone(am.protected_reason(path), path)

    def test_ordinary_paths(self):
        for path in (
            "recipes/collections/backyard-chef-1.json",
            "weather/weather.css",
            "stocks/stocks.css",
            "README.md",
            "games.css",
            "gamestuff/readme.txt",
            "paper-trading/practice/backtests/x/study.py",
            "paper-trading/logs/decisions/2026-12-24.jsonl",
            "scripts/update-weather.py",
        ):
            self.assertIsNone(am.protected_reason(path), path)

    def test_games_index_page_is_a_game_folder(self):
        self.assertIsNotNone(am.protected_reason("games/index.html"))

    def test_reasons_sorted_unique(self):
        got = am.guard_reasons(["ops/a", "ops/b", "weather/x.css", ".github/x"])
        self.assertEqual(got, [".github/", "ops/"])


class Checks(unittest.TestCase):
    def run_(self, name, status="completed", conclusion="success"):
        return {"name": name, "status": status, "conclusion": conclusion}

    def test_passed_and_self_ignored(self):
        runs = [self.run_("a"), self.run_("b", conclusion="skipped"), self.run_("auto-merge", "in_progress", None)]
        self.assertEqual(am.checks_state(runs, []), ("passed", []))

    def test_no_checks_is_passed(self):
        self.assertEqual(am.checks_state([], []), ("passed", []))

    def test_pending(self):
        runs = [self.run_("a"), self.run_("b", "in_progress", None)]
        self.assertEqual(am.checks_state(runs, []), ("pending", ["b"]))

    def test_failed_wins(self):
        runs = [self.run_("a", conclusion="failure"), self.run_("b", "queued", None)]
        self.assertEqual(am.checks_state(runs, []), ("failed", ["a"]))

    def test_cancelled_and_timed_out_fail(self):
        for c in ("cancelled", "timed_out", "action_required", "stale"):
            self.assertEqual(am.checks_state([self.run_("a", conclusion=c)], [])[0], "failed", c)

    def test_legacy_status(self):
        self.assertEqual(am.checks_state([], [{"context": "ci", "state": "pending"}])[0], "pending")
        self.assertEqual(am.checks_state([], [{"context": "ci", "state": "error"}])[0], "failed")


class Gate(unittest.TestCase):
    def run_(self, name, status="completed", conclusion="success", started="2026-12-10T00:00:00Z", id_=1):
        return {"name": name, "status": status, "conclusion": conclusion, "started_at": started, "id": id_}

    def test_success_passes(self):
        self.assertEqual(am.gate_state([self.run_("ci-gate"), self.run_("other", conclusion="skipped")], [])[0], "passed")

    def test_missing_is_pending(self):
        self.assertEqual(am.gate_state([], [])[0], "pending")
        self.assertEqual(am.gate_state([self.run_("other")], [])[0], "pending")

    def test_running_is_pending(self):
        self.assertEqual(am.gate_state([self.run_("ci-gate", "in_progress", None)], [])[0], "pending")

    def test_only_success_passes(self):
        for c in ("failure", "cancelled", "timed_out", "skipped", "neutral", "action_required", "stale"):
            self.assertEqual(am.gate_state([self.run_("ci-gate", conclusion=c)], [])[0], "failed", c)

    def test_latest_run_decides(self):
        runs = [
            self.run_("ci-gate", conclusion="failure", started="2026-12-10T00:00:00Z", id_=1),
            self.run_("ci-gate", conclusion="success", started="2026-12-10T01:00:00Z", id_=2),
        ]
        self.assertEqual(am.gate_state(runs, [])[0], "passed")
        runs[1]["conclusion"] = "failure"
        runs[0]["conclusion"] = "success"
        self.assertEqual(am.gate_state(runs, [])[0], "failed")

    def test_legacy_status(self):
        self.assertEqual(am.gate_state([], [{"context": "ci-gate", "state": "success"}])[0], "passed")
        self.assertEqual(am.gate_state([], [{"context": "ci-gate", "state": "pending"}])[0], "pending")
        self.assertEqual(am.gate_state([], [{"context": "ci-gate", "state": "failure"}])[0], "failed")


class Eligibility(unittest.TestCase):
    base = {
        "state": "OPEN", "isDraft": False, "isCrossRepository": False,
        "baseRefName": "main", "author": {"login": "mondosupreme7"}, "labels": [],
    }

    def pr(self, **kw):
        d = dict(self.base)
        d.update(kw)
        return d

    def test_ok(self):
        self.assertIsNone(am.pr_skip_reason(self.pr()))

    def test_not_ours(self):
        self.assertTrue(am.pr_skip_reason(self.pr(isDraft=True)))
        self.assertTrue(am.pr_skip_reason(self.pr(isCrossRepository=True)))
        self.assertTrue(am.pr_skip_reason(self.pr(baseRefName="dev")))
        self.assertTrue(am.pr_skip_reason(self.pr(author={"login": "someone"})))
        self.assertTrue(am.pr_skip_reason(self.pr(state="CLOSED")))

    def test_hold_labels(self):
        self.assertEqual(am.hold_labels(self.pr(labels=[{"name": "Do-Not-Merge"}, {"name": "x"}])), ["do-not-merge"])


class MergeTimeGuard(unittest.TestCase):
    """handle() must never merge a PR that is a draft or carries a hold label."""

    def setUp(self):
        self.saved = {n: getattr(am, n) for n in (
            "view", "changed_paths", "settle", "head_checks", "merge", "flag", "unflag")}
        self.merged, self.flagged, self.unflagged = [], [], []
        am.changed_paths = lambda n: ["recipes/x.json"]
        am.settle = lambda sha, w, g: ("passed", [])
        am.head_checks = lambda sha: ([{"name": "ci-gate", "status": "completed", "conclusion": "success"}], [])
        am.merge = lambda n, pr: self.merged.append(n)
        am.flag = lambda n, why: self.flagged.append(why)
        am.unflag = lambda n, pr: self.unflagged.append(n)
        self.sleep = am.time.sleep
        am.time.sleep = lambda s: None

    def tearDown(self):
        for n, f in self.saved.items():
            setattr(am, n, f)
        am.time.sleep = self.sleep

    def pr(self, **kw):
        d = dict(number=1, title="t", state="OPEN", isDraft=False, isCrossRepository=False,
                 baseRefName="main", headRefOid="abc", author={"login": am.AUTHOR},
                 labels=[], mergeable="MERGEABLE", mergeStateStatus="CLEAN")
        d.update(kw)
        return d

    def views(self, *states):
        seq = list(states)
        am.view = lambda n: seq.pop(0) if len(seq) > 1 else seq[0]

    def run_handle(self):
        return am.handle(1, 0, 0)

    def test_clean_pr_still_merges(self):
        self.views(self.pr())
        self.run_handle()
        self.assertEqual(self.merged, [1])

    def test_hold_label_at_start_blocks(self):
        for lab in ("needs-director", "do-not-merge", "hold", "Needs-Director"):
            self.merged.clear()
            self.views(self.pr(labels=[{"name": lab}]))
            self.run_handle()
            self.assertEqual(self.merged, [], lab)

    def test_draft_blocks(self):
        self.views(self.pr(isDraft=True))
        self.run_handle()
        self.assertEqual(self.merged, [])

    def test_label_added_before_final_check_blocks(self):
        for lab in ("needs-director", "do-not-merge", "hold"):
            self.merged.clear()
            self.views(self.pr(), self.pr(), self.pr(labels=[{"name": lab}]))
            self.run_handle()
            self.assertEqual(self.merged, [], lab)
            self.assertEqual(self.unflagged, [], lab)

    def test_turned_draft_before_final_check_blocks(self):
        self.views(self.pr(), self.pr(), self.pr(isDraft=True))
        self.run_handle()
        self.assertEqual(self.merged, [])

    def test_needs_director_is_never_removed(self):
        self.views(self.pr(labels=[{"name": "needs-director"}]))
        self.run_handle()
        self.assertEqual(self.unflagged, [])


class MergeCallGuard(unittest.TestCase):
    """merge() itself re-reads labels over REST right before calling gh pr merge."""

    def setUp(self):
        self.saved = {n: getattr(am, n) for n in ("gh", "api_json", "repo")}
        self.calls = []
        am.repo = lambda: "o/r"
        am.gh = lambda *a, **k: self.calls.append(a)

    def tearDown(self):
        for n, f in self.saved.items():
            setattr(am, n, f)

    def rest(self, labels, draft=False):
        am.api_json = lambda path, *e: {"labels": [{"name": x} for x in labels], "draft": draft}

    def run_merge(self):
        am.merge(1, {"headRefOid": "abc", "title": "t"})

    def merged(self):
        return any(c[:2] == ("pr", "merge") for c in self.calls)

    def test_clean_pr_merges(self):
        self.rest(["tiny-self-merge"])
        self.run_merge()
        self.assertTrue(self.merged())

    def test_hold_label_at_merge_call_blocks(self):
        for lab in ("needs-director", "Needs-Director", "do-not-merge", "hold"):
            self.calls.clear()
            self.rest([lab])
            self.run_merge()
            self.assertFalse(self.merged(), lab)

    def test_draft_at_merge_call_blocks(self):
        self.rest([], draft=True)
        self.run_merge()
        self.assertFalse(self.merged())

    def test_unreadable_labels_block(self):
        def boom(path, *e):
            raise SystemExit("gh api failed")
        am.api_json = boom
        self.run_merge()
        self.assertFalse(self.merged())


if __name__ == "__main__":
    unittest.main()
