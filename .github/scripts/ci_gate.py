#!/usr/bin/env python3
"""The ci-gate checks. Run by .github/workflows/ci.yml; also runs locally:

    python3 .github/scripts/ci_gate.py

Standard library only. Every step always runs and reports PASS or FAIL, so one
failure never hides another. Exit code 1 if any step failed.

Changed paths only decide which extra steps run. The test suites, JSON and HTML
checks are fast (a few seconds), so they always run: a skipped suite can never
hide a break. Extra steps:
  - planting/plants.json or its validator changed: validate-plants-json.py
"""
import json
import os
import subprocess
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "source", "track", "wbr"}


def git(*args):
    res = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return res.stdout.split("\n") if res.returncode == 0 else []


def tracked(*patterns):
    return sorted(p for p in git("ls-files", "--", *patterns) if p)


def changed_paths():
    """Files changed against the PR base, or None when unknown (run everything)."""
    base = os.environ.get("BASE_SHA", "").strip()
    if not base or set(base) == {"0"}:
        return None
    res = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=ROOT,
                         capture_output=True, text=True)
    if res.returncode != 0:
        return None
    return [p for p in res.stdout.split("\n") if p]


def run(cmd):
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    out = (res.stdout + res.stderr).strip()
    return res.returncode == 0, out


def run_live(cmd):
    """Run a command with stdout/stderr inherited so Actions can see ::add-mask::."""
    res = subprocess.run(cmd, cwd=ROOT)
    return res.returncode == 0, ""


class TagBalance(HTMLParser):
    """Flags a closing tag that does not match the open element, and elements left open."""

    def __init__(self):
        super().__init__()
        self.stack, self.errors = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append((tag, self.getpos()[0]))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()
            return
        if tag in [t for t, _ in self.stack]:
            while self.stack and self.stack[-1][0] != tag:
                t, line = self.stack.pop()
                self.errors.append(f"<{t}> opened on line {line} is not closed before </{tag}> on line {self.getpos()[0]}")
            self.stack.pop()
        else:
            self.errors.append(f"stray </{tag}> on line {self.getpos()[0]}")


def check_json():
    bad = []
    files = tracked("*.json")
    for f in files:
        try:
            with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
                json.load(fh)
        except (ValueError, UnicodeDecodeError) as exc:
            bad.append(f"{f}: {exc}")
    return not bad, f"{len(files)} tracked JSON files checked" + ("".join("\n" + b for b in bad))


def check_html():
    bad = []
    files = tracked("*.html")
    for f in files:
        with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
            text = fh.read()
        low = text.lower()
        problems = []
        if not text.strip():
            problems.append("empty file")
        for needle in ("<!doctype html", "<html", "</body>"):
            if needle not in low:
                problems.append(f"missing {needle}")
        parser = TagBalance()
        parser.feed(text)
        parser.close()
        problems += parser.errors
        problems += [f"<{t}> opened on line {line} is never closed" for t, line in parser.stack
                     if t not in ("html", "body", "head")]
        if problems:
            bad.append(f"{f}: " + "; ".join(problems[:5]))
    return not bad, f"{len(files)} tracked HTML files checked" + ("".join("\n" + b for b in bad))


def check_head_tags():
    """Top-level */index.html must link the touch icon and manifest and set a theme color.

    404/index.html is skipped. Color values are checked by ops/check_theme_color.py.
    """
    bad = []
    count = 0
    for name in sorted(os.listdir(ROOT)):
        if name == "404" or not os.path.isdir(os.path.join(ROOT, name)):
            continue
        rel = name + "/index.html"
        full = os.path.join(ROOT, rel)
        if not os.path.isfile(full):
            continue
        count += 1
        with open(full, encoding="utf-8") as fh:
            head = fh.read().split("</head>", 1)[0].lower()
        missing = []
        if "apple-touch-icon" not in head:
            missing.append("apple-touch-icon")
        if 'rel="manifest"' not in head and "rel='manifest'" not in head:
            missing.append('rel="manifest"')
        if 'name="theme-color"' not in head and "name='theme-color'" not in head:
            missing.append('<meta name="theme-color">')
        if missing:
            bad.append(f"{rel}: missing {', '.join(missing)}")
    detail = f"{count} top-level index.html files checked"
    if bad:
        detail += "".join("\n" + line for line in bad)
    return not bad, detail


def check_toast_popover():
    """Closed #toast popovers must stay hidden.

    A browser timeout check needs a browser in the workflow. This static check
    keeps the site-wide closed-popover rule and requires popover=manual on #toast.
    """
    bad = []
    css_path = os.path.join(ROOT, "readable.css")
    with open(css_path, encoding="utf-8") as fh:
        css = "".join(fh.read().split())
    rule = "#toast[popover]:not(:popover-open){display:none!important}"
    if rule not in css:
        bad.append("readable.css: missing " + rule)
    count = 0
    for f in tracked("*.html"):
        with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
            text = fh.read()
        if 'id="toast"' not in text and "id='toast'" not in text:
            continue
        count += 1
        if 'id="toast" popover="manual"' not in text and "id='toast' popover='manual'" not in text:
            bad.append(f"{f}: #toast is missing popover=\"manual\"")
    detail = f"{count} #toast elements checked"
    if bad:
        detail += "".join("\n" + line for line in bad)
    return not bad, detail


def check_js_syntax():
    bad = []
    files = tracked("*.js", "*.mjs")
    for f in files:
        ok, out = run(["node", "--check", f])
        if not ok:
            bad.append(f"{f}: {out.splitlines()[-1] if out else 'syntax error'}")
    return not bad, f"{len(files)} tracked JS files checked with node --check" + ("".join("\n" + b for b in bad))


def main():
    py = sys.executable
    steps = []  # (name, command or function)

    # Ops tests, exactly what ops-tests.yml runs.
    steps.append(("ops tests (.github/scripts)", [py, "-m", "unittest", "discover", "-s", ".github/scripts", "-p", "test_*.py"]))
    # scripts/test_*.py and scripts/*.mjs tests.
    for t in tracked("scripts/test_*.py"):
        steps.append((t, [py, "-m", "unittest", t]))
    for t in tracked("scripts/test_*.mjs"):
        steps.append((t, ["node", t]))
    # The day-trade engine tests that day-trade.yml runs on its PRs.
    for t in tracked("stocks/day-trade/engine/scripts/test_*.py"):
        steps.append((t, [py, t]))
    if os.path.exists(os.path.join(ROOT, "workers/cron-dispatch/test.mjs")):
        steps.append(("workers/cron-dispatch/test.mjs", ["node", "workers/cron-dispatch/test.mjs"]))

    changed = changed_paths()
    print("changed paths: " + ("unknown, running every step" if changed is None else ", ".join(changed) or "none"))
    if changed is None or any(p in ("planting/plants.json", ".github/scripts/validate-plants-json.py") for p in changed):
        steps.append(("planting/plants.json schema", [py, ".github/scripts/validate-plants-json.py"]))

    steps.append(("JSON validity (every tracked *.json)", check_json))
    steps.append(("HTML sanity (every tracked *.html)", check_html))
    steps.append(("Head tags (top-level */index.html)", check_head_tags))
    steps.append(("JS syntax (every tracked *.js, *.mjs)", check_js_syntax))
    steps.append(("Toast popover hide rule", check_toast_popover))
    # FAIL pairs exit 1. Retro canvas NOTE lines stay non-fatal.
    steps.append(("theme contrast (ops/check_theme_contrast.py)", [py, "ops/check_theme_contrast.py"]))
    steps.append(("theme color (ops/check_theme_color.py)", [py, "ops/check_theme_color.py"]))
    # Added-line privacy scan. Secrets arrive via env from ci.yml; missing
    # secrets skip those categories with a warning rather than failing.
    steps.append(("privacy lint (added lines)", [py, ".github/scripts/privacy_lint.py"]))
    # Study-record PRs may change only one study folder; other events skip.
    steps.append(("study path guard", [py, ".github/scripts/study_path_guard.py"]))

    failed = []
    for name, step in steps:
        live = isinstance(step, list) and step[-1:] == [".github/scripts/privacy_lint.py"]
        if callable(step):
            ok, out = step()
        elif live:
            ok, out = run_live(step)
        else:
            ok, out = run(step)
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
        if not ok:
            failed.append(name)
            if out:
                print("\n".join("      " + line for line in out.splitlines()[-40:]))
        elif name.startswith(("JSON", "HTML", "JS", "Head")):
            print("      " + out.splitlines()[0])
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"### ci-gate: {len(steps) - len(failed)}/{len(steps)} steps passed\n\n")
            for name in failed:
                fh.write(f"- FAIL: {name}\n")
    if failed:
        print(f"ci-gate failed: {', '.join(failed)}")
        return 1
    print(f"ci-gate passed: {len(steps)} steps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
