#!/usr/bin/env python3
"""Squash-merge a team PR once its checks pass, unless a guard says a person must look.

Used by .github/workflows/auto-merge.yml. Standard library plus the `gh` CLI that
ships on the runner. GH_TOKEN comes from the workflow. Nothing here prints a token.

Decision order for one pull request:
  1. Not ours (draft, closed, fork, wrong base, wrong author): do nothing.
  2. Carries a hold label (needs-director, do-not-merge, hold): stop and leave
     it alone. Guarded (touches a protected path): add the needs-director label
     and stop. Director merges these by hand.
  3. Checks still running: wait (pull_request mode) or stop (workflow_run mode).
  4. Checks failed: add needs-director and say why, once.
  5. The ci-gate check has not concluded success on the head commit: do not
     merge. Missing or still running counts as pending; any other conclusion
     (or a legacy status that is not success) adds needs-director.
  6. Mergeable and green: re-fetch the PR and stop if it is now a draft, closed
     or carries a hold label; otherwise hand it to merge().
  7. merge() reads the labels once more straight from the REST API and stops if
     a hold label (needs-director, do-not-merge, hold) or a draft is there now,
     or if the labels cannot be read. Otherwise it squash-merges at the exact
     head SHA, then dispatches pages.yml, because a merge made with
     GITHUB_TOKEN does not start it.
"""
import argparse
import json
import os
import subprocess
import sys
import time

AUTHOR = "mondosupreme7"
BASE = "main"
LABEL = "needs-director"
HOLD_LABELS = {LABEL, "do-not-merge", "hold"}
SELF_CHECK = "auto-merge"  # this workflow's job name; never wait on ourselves
MARK = "<!-- auto-merge-note -->"

# Paths that only a person may merge.
PROTECTED_PREFIXES = (".github/", "ops/", "workers/", "stocks/.rerun/")
PROTECTED_BASENAMES = {"swing-params.json", "rules.md"}
# The game-studio folders. Director plays a game PR through before it merges.
GAME_DIRS = (
    "8ball", "arcade", "cinderwell", "connections", "crossword", "escape", "fps",
    "games", "hopline", "ladder", "mmo", "needlewake", "nightford", "pet", "phosphor",
    "runner", "saltflare", "solitaire", "tidepool", "town", "vendor", "wordle",
)
# Trading code: rule changes need Strategy Tester's pass (Director, 2026-12-24).
TRADING_PREFIXES = ("paper-trading/", "stocks/day-trade/engine/")
TRADING_EXEMPT = ("paper-trading/practice/", "paper-trading/logs/")
TRADING_SCRIPT_WORDS = ("paper", "swing", "trade", "guardrail", "oversold")
GAME_FILES = {"mondo-juice.js"}

OK_CONCLUSIONS = {"success", "neutral", "skipped"}
GATE_CHECK = "ci-gate"  # job name in .github/workflows/ci.yml; must conclude success


def protected_reason(path):
    """Return why one changed path is guarded, or None."""
    p = path or ""
    while p.startswith("./") or p.startswith("/"):
        p = p[2:] if p.startswith("./") else p[1:]
    low = p.lower()
    for prefix in PROTECTED_PREFIXES:
        if low.startswith(prefix):
            return f"{prefix}"
    if os.path.basename(low) in PROTECTED_BASENAMES:
        return os.path.basename(low)
    top = low.split("/", 1)[0]
    if "/" in low and top in GAME_DIRS:
        return f"{top}/ (game)"
    if low in GAME_FILES:
        return f"{low} (game)"
    if low.endswith((".py", ".js")):
        if low.startswith(TRADING_PREFIXES) and not low.startswith(TRADING_EXEMPT):
            return f"{top}/ (trading code)"
        if top == "scripts" and any(w in os.path.basename(low) for w in TRADING_SCRIPT_WORDS):
            return "scripts/ (trading code)"
    return None


def guard_reasons(paths):
    """Sorted unique reasons across every changed path."""
    found = {r for r in (protected_reason(p) for p in paths) if r}
    return sorted(found)


def checks_state(check_runs, statuses):
    """('pending'|'failed'|'passed', [names]) from check runs and legacy statuses."""
    pending, failed = [], []
    for run in check_runs:
        name = run.get("name", "")
        if name == SELF_CHECK:
            continue
        if run.get("status") != "completed":
            pending.append(name)
        elif run.get("conclusion") not in OK_CONCLUSIONS:
            failed.append(name)
    for st in statuses:
        state = st.get("state")
        name = st.get("context", "")
        if state == "pending":
            pending.append(name)
        elif state in ("failure", "error"):
            failed.append(name)
    if failed:
        return "failed", sorted(failed)
    if pending:
        return "pending", sorted(pending)
    return "passed", []


def gate_state(check_runs, statuses):
    """('passed'|'pending'|'failed', detail) for the required ci-gate check on the head."""
    gates = [r for r in check_runs if r.get("name") == GATE_CHECK]
    legacy = [s for s in statuses if s.get("context") == GATE_CHECK]
    if not gates and not legacy:
        return "pending", "ci-gate has not reported yet"
    if gates:
        latest = max(gates, key=lambda r: (r.get("started_at") or "", r.get("id") or 0))
        if latest.get("status") != "completed":
            return "pending", "ci-gate is still running"
        if latest.get("conclusion") != "success":
            return "failed", f"ci-gate concluded {latest.get('conclusion')}"
    for st in legacy:
        if st.get("state") == "pending":
            return "pending", "ci-gate is still running"
        if st.get("state") != "success":
            return "failed", f"ci-gate status is {st.get('state')}"
    return "passed", ""


def pr_skip_reason(pr):
    """Why this PR is not ours to touch at all, or None."""
    if pr.get("state") != "OPEN":
        return "not open"
    if pr.get("isDraft"):
        return "draft"
    if pr.get("isCrossRepository"):
        return "from a fork"
    if pr.get("baseRefName") != BASE:
        return f"base is not {BASE}"
    if (pr.get("author") or {}).get("login") != AUTHOR:
        return "author is not the owner account"
    return None


def hold_labels(pr):
    names = {(x.get("name") or "").lower() for x in pr.get("labels") or []}
    return sorted(names & HOLD_LABELS)


# ---------------------------------------------------------------- gh helpers
def gh(*args, check=True):
    res = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and res.returncode != 0:
        # gh never echoes the token; print only its own error text.
        sys.stderr.write(res.stderr.strip()[:500] + "\n")
        raise SystemExit(f"gh {' '.join(args[:3])} failed")
    return res


def api_json(path, *extra):
    return json.loads(gh("api", path, *extra).stdout or "null")


def repo():
    return os.environ["GITHUB_REPOSITORY"]


def view(number):
    out = gh(
        "pr", "view", str(number), "--json",
        "number,title,state,isDraft,isCrossRepository,baseRefName,headRefOid,author,"
        "labels,mergeable,mergeStateStatus",
    ).stdout
    return json.loads(out)


def changed_paths(number):
    paths = []
    page = 1
    while True:
        rows = api_json(f"repos/{repo()}/pulls/{number}/files?per_page=100&page={page}")
        for row in rows:
            paths.append(row["filename"])
            if row.get("previous_filename"):
                paths.append(row["previous_filename"])
        if len(rows) < 100:
            break
        page += 1
        if page > 30:  # 3000 files is the API ceiling; treat as guarded
            paths.append(".github/too-many-files")
            break
    return paths


def head_checks(sha):
    runs = api_json(f"repos/{repo()}/commits/{sha}/check-runs?per_page=100")
    status = api_json(f"repos/{repo()}/commits/{sha}/status")
    return runs.get("check_runs", []), (status or {}).get("statuses", [])


def ensure_label():
    gh("label", "create", LABEL, "--color", "D93F0B", "--force",
       "--description", "A person (Director) must review or merge this PR", check=False)


def flag(number, why):
    ensure_label()
    gh("pr", "edit", str(number), "--add-label", LABEL, check=False)
    comments = api_json(f"repos/{repo()}/issues/{number}/comments?per_page=100") or []
    note = f"{MARK}\nAuto-merge left this for Director: {why}."
    if not any(MARK in (c.get("body") or "") and why in (c.get("body") or "") for c in comments):
        gh("pr", "comment", str(number), "--body", note, check=False)
    print(f"PR #{number}: needs-director ({why})")


def unflag(number, pr):
    if LABEL in {(x.get("name") or "").lower() for x in pr.get("labels") or []}:
        gh("pr", "edit", str(number), "--remove-label", LABEL, check=False)


def rest_state(number):
    """(label names, is draft) read straight from the REST API, lower-cased names.

    gh pr view goes through GraphQL; this is a second, independent read taken
    right before the merge call, so a needs-director label added moments earlier
    is seen. Raises if the read fails, and the caller then does not merge.
    """
    data = api_json(f"repos/{repo()}/pulls/{number}") or {}
    names = {(x.get("name") or "").lower() for x in data.get("labels") or []}
    return names, bool(data.get("draft"))


def merge(number, pr):
    sha = pr["headRefOid"]
    # Last look at the labels, immediately before merging. Fail closed.
    try:
        names, draft = rest_state(number)
    except (SystemExit, ValueError) as err:
        print(f"PR #{number}: not merged (could not re-read labels before merge: {err})")
        return
    held = sorted(names & HOLD_LABELS)
    if held or draft:
        why = "held by label " + ", ".join(held) if held else "draft"
        print(f"PR #{number}: not merged at merge call ({why})")
        return
    subject = f"{pr['title']} (#{number})"
    gh("pr", "merge", str(number), "--squash", "--match-head-commit", sha,
       "--subject", subject, "--body", "")
    print(f"PR #{number}: merged at {sha[:7]}")
    # A merge made with GITHUB_TOKEN does not start pages.yml; dispatch it.
    gh("workflow", "run", "pages.yml", "--ref", BASE)
    print("Dispatched pages.yml")


def settle(sha, wait_seconds, grace):
    """Wait for checks on sha. Returns (state, names)."""
    time.sleep(grace)  # let path-filtered workflows register
    deadline = time.time() + wait_seconds
    while True:
        runs, statuses = head_checks(sha)
        state, names = checks_state(runs, statuses)
        if state != "pending" or time.time() >= deadline:
            return state, names
        time.sleep(30)


def handle(number, wait_seconds, grace):
    pr = view(number)
    skip = pr_skip_reason(pr)
    if skip:
        print(f"PR #{number}: skipped ({skip})")
        return 0
    held = hold_labels(pr)
    if held:
        # A hold label (needs-director, do-not-merge, hold) means a person
        # decides. Leave the PR and its labels alone.
        print(f"PR #{number}: held by label {', '.join(held)}; not merged")
        return 0
    reasons = guard_reasons(changed_paths(number))
    if reasons:
        flag(number, "it touches " + ", ".join(reasons))
        return 0
    sha = pr["headRefOid"]
    state, names = settle(sha, wait_seconds, grace)
    if state == "pending":
        print(f"PR #{number}: checks still running ({', '.join(names)}); a later run will retry")
        return 0
    pr = view(number)  # fresh: head may have moved while we waited
    if pr["headRefOid"] != sha or pr_skip_reason(pr) or hold_labels(pr):
        print(f"PR #{number}: changed while waiting; a later run will decide")
        return 0
    if state == "failed":
        flag(number, "checks failed: " + ", ".join(names))
        return 0
    gate, detail = gate_state(*head_checks(sha))
    if gate == "pending":
        print(f"PR #{number}: not merged ({detail}); a later run will retry")
        return 0
    if gate == "failed":
        flag(number, detail)
        return 0
    if pr.get("mergeable") == "UNKNOWN":
        time.sleep(10)
        pr = view(number)
    if pr.get("mergeable") != "MERGEABLE" or pr.get("mergeStateStatus") not in ("CLEAN", "HAS_HOOKS", "UNSTABLE"):
        flag(number, f"not mergeable ({pr.get('mergeable')}/{pr.get('mergeStateStatus')})")
        return 0
    # Final check at merge time: re-fetch the PR right before merging, so a
    # draft or a hold label (needs-director, do-not-merge, hold) added while
    # this run was deciding always stops the merge. Never remove a label.
    fresh = view(number)
    stop = pr_skip_reason(fresh)
    if not stop and fresh["headRefOid"] != sha:
        stop = "head moved"
    held = hold_labels(fresh)
    if not stop and held:
        stop = "held by label " + ", ".join(held)
    if stop:
        print(f"PR #{number}: not merged at final check ({stop})")
        return 0
    merge(number, fresh)
    return 0


def prs_for_sha(sha):
    rows = api_json(f"repos/{repo()}/commits/{sha}/pulls") or []
    return [r["number"] for r in rows if r.get("state") == "open"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pr", type=int)
    ap.add_argument("--sha")
    ap.add_argument("--wait-seconds", type=int, default=1500)
    ap.add_argument("--grace", type=int, default=45)
    args = ap.parse_args()
    if args.pr:
        return handle(args.pr, args.wait_seconds, args.grace)
    if args.sha:
        for number in prs_for_sha(args.sha):
            handle(number, 0, 0)
        return 0
    raise SystemExit("need --pr or --sha")


if __name__ == "__main__":
    sys.exit(main())
