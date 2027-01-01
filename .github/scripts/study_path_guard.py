#!/usr/bin/env python3
"""Keep study-record pull requests inside one study folder.

Run by .github/scripts/ci_gate.py. Standard library only. Reads the pull request
event from GITHUB_EVENT_PATH; other events are skipped. Local use:
    python3 .github/scripts/study_path_guard.py --event event.json
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREFIX = "paper-trading/practice/backtests/"
BRANCH_PREFIX = "study/"
TITLE_PREFIX = "add study record"
LABEL = "tiny-self-merge"


def git(*args):
    res = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=False)
    return res.returncode, res.stdout


def changed_files(pr):
    """All paths changed since the merge base, including both sides of renames."""
    base = pr["base"]["ref"]
    ref = f"refs/remotes/origin/{base}"
    code, _ = git("show-ref", "--verify", "--quiet", ref)
    if code != 0:
        # The event's base commit is available even if the branch ref is not.
        code, _ = git(
            "fetch", "--no-tags", "origin",
            f"+refs/heads/{base}:refs/remotes/origin/{base}",
        )
        if code != 0:
            sha = pr["base"].get("sha", "")
            if not sha or set(sha) == {"0"}:
                raise RuntimeError("could not find the pull request base")
            ref = sha
    code, out = git(
        "diff", "--name-only", "-z", "--no-renames", "--no-ext-diff",
        "--ignore-submodules=none", f"{ref}...HEAD", "--",
    )
    if code != 0:
        raise RuntimeError("could not diff against the pull request base")
    return [os.fsdecode(p) for p in out.split(b"\0") if p]


def label_names(pr):
    return {
        (item.get("name", "") if isinstance(item, dict) else item)
        for item in (pr.get("labels") or [])
    }


def declared_study(pr):
    title = pr.get("title") or ""
    branch = (pr.get("head") or {}).get("ref") or ""
    return title.casefold().startswith(TITLE_PREFIX) or branch.startswith(BRANCH_PREFIX)


def is_study(pr, files):
    if declared_study(pr):
        return True
    return LABEL in label_names(pr) and any(p.startswith(PREFIX) for p in files)


def study_folder(path):
    if not path.startswith(PREFIX):
        return None
    parts = path[len(PREFIX):].split("/")
    if len(parts) < 2 or any(p in ("", ".", "..") for p in parts):
        return None
    return PREFIX + parts[0] + "/"


def display(path):
    # Escape unusual characters so a file name cannot inject workflow commands.
    if any(ord(c) < 32 or ord(c) == 127 for c in path):
        return json.dumps(path)
    return path


def check(pr, files):
    """Return (exit code, message)."""
    if not is_study(pr, files):
        return 0, "study path guard: not a study-record pull request; no restrictions"
    folders = sorted({f for p in files if (f := study_folder(p)) is not None})
    branch = (pr.get("head") or {}).get("ref") or ""
    allowed = folders[0] if folders else None
    if branch.startswith(BRANCH_PREFIX):
        expected = PREFIX + branch[len(BRANCH_PREFIX):] + "/"
        if expected in folders:
            allowed = expected
    stray = sorted(p for p in files if allowed is None or study_folder(p) != allowed)
    if not stray and len(folders) <= 1:
        return 0, f"study path guard: {len(files)} changed file(s) checked"
    lines = [
        "study path guard: a study-record pull request may change files only in a single "
        + PREFIX + "<study>/ folder."
    ]
    if len(folders) > 1:
        lines.append("Changed study folders:")
        lines.extend("  - " + display(f) for f in folders)
    if allowed:
        lines.append("Expected folder: " + display(allowed))
    lines.append("Stray files:")
    lines.extend("  - " + display(p) for p in stray)
    return 1, "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Study-record pull request path guard")
    parser.add_argument("--event", help="Read a saved pull request event payload")
    args = parser.parse_args(argv)
    if not args.event and os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        print("study path guard: not a pull_request event; skipped")
        return 0
    try:
        event_path = args.event or os.environ.get("GITHUB_EVENT_PATH", "")
        if not event_path:
            raise RuntimeError("pull request event payload is missing")
        with open(event_path, encoding="utf-8") as fh:
            pr = json.load(fh)["pull_request"]
        if not declared_study(pr) and LABEL not in label_names(pr):
            code, message = check(pr, [])
        else:
            code, message = check(pr, changed_files(pr))
        print(message)
        return code
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        detail = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        print("study path guard: " + detail)
        return 1


if __name__ == "__main__":
    sys.exit(main())
