#!/usr/bin/env python3
"""Choose the oversold-screener flags for one workflow run.

A push that edits stocks/.rerun/screener uses the weekday close-scan flags.
STOCKS_FORCE stays off, so the script's New York once-per-session check still
decides. workflow_dispatch, the Sunday constituent cron, and a push that does
not touch the marker keep the flags they already had.
"""

from __future__ import annotations

import json
import os
import sys

MARKER = "stocks/.rerun/screener"
SUNDAY_CRON = "15 12 * * 0"
FLAG_KEYS = ("force", "after_close", "refresh_universe", "universe_only")


def marker_touched(event):
    """True when a push payload adds, edits, or deletes the rerun marker."""
    if not isinstance(event, dict):
        return False
    commits = event.get("commits") or []
    if not isinstance(commits, list):
        commits = []
    heads = [commit for commit in commits if isinstance(commit, dict)]
    head = event.get("head_commit")
    if isinstance(head, dict):
        heads.append(head)
    paths = []
    for commit in heads:
        for key in ("added", "modified", "removed"):
            files = commit.get(key) or []
            if isinstance(files, list):
                paths.extend(item for item in files if isinstance(item, str))
    return MARKER in paths


def flags(event_name, schedule="", marker=False):
    """Return the four STOCKS_* switches as '0' or '1' strings."""
    force = after_close = refresh_universe = universe_only = "0"
    schedule = (schedule or "").strip()
    if event_name == "workflow_dispatch":
        force = refresh_universe = "1"
    elif event_name == "schedule" and schedule == SUNDAY_CRON:
        refresh_universe = universe_only = "1"
    elif event_name == "schedule" or (event_name == "push" and marker):
        after_close = "1"
    elif event_name == "push":
        force = refresh_universe = "1"
    return {
        "force": force,
        "after_close": after_close,
        "refresh_universe": refresh_universe,
        "universe_only": universe_only,
    }


def main():
    event_name = os.environ.get("EVENT_NAME", "")
    schedule = os.environ.get("SCHEDULE", "") or ""
    marker = False
    if event_name == "push":
        with open(os.environ["EVENT_PATH"], encoding="utf-8") as handle:
            marker = marker_touched(json.load(handle))
    chosen = flags(event_name, schedule, marker)
    text = "".join(f"{key}={chosen[key]}\n" for key in FLAG_KEYS)
    dest = os.environ.get("GITHUB_OUTPUT")
    if dest:
        with open(dest, "a", encoding="utf-8") as handle:
            handle.write(text)
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
