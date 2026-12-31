#!/usr/bin/env python3
"""Check cache-bust versions in sw.js SHELL against the live HTML tags.

Python 3 standard library only.

  python3 ops/check_asset_versions.py
  python3 ops/check_asset_versions.py --base origin/main

With no --base, every HTML tag that loads a SHELL asset must use the
SHELL ?v= key, shell.js / shell.css must agree on every page, and any
local CSS/JS asset loaded from <script>/<link> tags must use the same
?v= value on every page (relative URLs are resolved against the page;
a tag without ?v= counts as a different value).

With --base <ref>, also require a CACHE bump when the PR changes a SHELL
file, a ?v= key, or sw.js itself. Changed files come from
`git diff --name-only <merge-base>...HEAD`. Whenever sw.js differs from
the merge-base, the CACHE value is always compared. The numeric CACHE
version in the working tree sw.js (`var CACHE = 'mondo-shell-vN'`) must
be strictly greater than the CACHE version on the tip of <ref>, not the
merge-base. A missing base, a first commit, or no changes passes with a
clear message.

Exit 0 when every check passes, 1 when any mismatch is found.
"""
from __future__ import print_function

import argparse
import os
import re
import subprocess
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELL_RE = re.compile(r"var\s+SHELL\s*=\s*\[(.*?)\];", re.S)
ENTRY_RE = re.compile(r"""['"]([^'"]+)['"]""")
ASSET_RE = re.compile(r"^(?P<path>/[^?]+)\?v=(?P<ver>[^&]+)$")
CACHE_RE = re.compile(r"""var\s+CACHE\s*=\s*['"]mondo-shell-v(\d+)['"]""")


class TagParser(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self)
        self.urls = []
        self.located = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("script", "link"):
            return
        data = dict(attrs)
        url = data.get("src") or data.get("href")
        if url:
            self.urls.append(url)
            self.located.append((url, self.getpos()[0]))


def read(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def html_files():
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [name for name in dirnames if name not in (".git", "node_modules")]
        for name in filenames:
            if name.endswith(".html"):
                found.append(os.path.join(dirpath, name))
    return sorted(found)


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def urls_from_html(text):
    parser = TagParser()
    parser.feed(text or "")
    return parser.urls


def page_urls(path):
    return urls_from_html(read(path))


def split_asset(url):
    if not url or url.startswith(("http://", "https://", "//", "data:")):
        return None
    clean = url.split("#", 1)[0]
    if clean.startswith("./"):
        clean = clean[2:]
    match = ASSET_RE.match(clean if clean.startswith("/") else "/" + clean)
    if match:
        return match.group("path"), match.group("ver")
    path = clean.split("?", 1)[0]
    if not path.startswith("/"):
        path = "/" + path
    return path, None


def normalize_asset_path(path):
    """Turn /../../shell.js into /shell.js so relative HTML tags still match SHELL."""
    if not path:
        return path
    parts = []
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    return "/" + "/".join(parts) if parts else "/"


def parse_shell_entries(text):
    if not text:
        return []
    block = SHELL_RE.search(text)
    if not block:
        return []
    return ENTRY_RE.findall(block.group(1))


def shell_versions_from_text(text):
    versions = {}
    for entry in parse_shell_entries(text):
        parsed = split_asset(entry)
        if parsed and parsed[1] is not None and "?v=" in entry:
            versions[normalize_asset_path(parsed[0])] = parsed[1]
    return versions


def shell_files_from_text(text):
    files = set()
    for entry in parse_shell_entries(text):
        parsed = split_asset(entry)
        if not parsed:
            continue
        path = normalize_asset_path(parsed[0])
        if path == "/":
            files.add("index.html")
        else:
            files.add(path.lstrip("/"))
    return files


def parse_cache_version(text):
    if not text:
        return None
    match = CACHE_RE.search(text)
    if not match:
        return None
    return int(match.group(1))


def cache_label(version):
    if version is None:
        return "(missing)"
    return "mondo-shell-v%d" % version


def shell_versions():
    text = read(os.path.join(ROOT, "sw.js"))
    block = SHELL_RE.search(text)
    if not block:
        raise SystemExit("sw.js SHELL array not found")
    versions = {}
    for entry in ENTRY_RE.findall(block.group(1)):
        parsed = split_asset(entry)
        if parsed and parsed[1] is not None and "?v=" in entry:
            versions[parsed[0]] = parsed[1]
    return versions


def is_cruises(page):
    return page == "cruises" or page.startswith("cruises/")


def check_shell_against_pages(versions, pages):
    mismatches = []
    for path in pages:
        page = rel(path)
        for url in page_urls(path):
            parsed = split_asset(url)
            if not parsed:
                continue
            asset, ver = parsed
            if asset not in versions:
                continue
            expected = versions[asset]
            if ver != expected:
                shown = ver if ver is not None else "(none)"
                mismatches.append(
                    "%s loads %s?v=%s; sw.js SHELL has %s?v=%s" % (
                        page, asset, shown, asset, expected
                    )
                )
    return mismatches


def check_shell_versions(pages):
    mismatches = []
    seen = {"/shell.js": {}, "/shell.css": {}}
    for path in pages:
        page = rel(path)
        for url in page_urls(path):
            parsed = split_asset(url)
            if not parsed:
                continue
            asset, ver = parsed
            if asset not in seen:
                continue
            seen[asset].setdefault(ver, []).append(page)
    for asset, groups in seen.items():
        if len(groups) <= 1:
            continue
        detail = []
        for ver in sorted(groups, key=lambda item: (item is None, str(item))):
            shown = ver if ver is not None else "(none)"
            detail.append("v=%s on %s" % (shown, ", ".join(groups[ver])))
        mismatches.append("%s versions differ: %s" % (asset, "; ".join(detail)))
    return mismatches


def page_refs(path):
    """Return (url, line) for every script src / link href on the page."""
    parser = TagParser()
    parser.feed(read(path))
    return parser.located


def resolve_page_asset(page, url):
    """Resolve a local tag URL against its page to (site path, ?v= or None).

    Relative URLs such as paper/paper.js on stocks/index.html and
    ../paper/paper.js on stocks/challenge/index.html both resolve to
    /stocks/paper/paper.js, so the same file is compared across pages.
    Returns None for external, protocol-relative, and data: URLs.
    """
    if not url or url.startswith(("http://", "https://", "//", "data:")):
        return None
    clean = url.split("#", 1)[0]
    path_part, _sep, query = clean.partition("?")
    if not path_part:
        return None
    ver = None
    for item in query.split("&"):
        if item.startswith("v=") and len(item) > 2:
            ver = item[2:]
            break
    if path_part.startswith("/"):
        joined = path_part
    else:
        folder = os.path.dirname(page)
        joined = "/" + (folder + "/" if folder else "") + path_part
    return normalize_asset_path(joined), ver


def version_sort_key(ver):
    if ver is None:
        return (2, 0, "")
    if ver.isdigit():
        return (0, int(ver), "")
    return (1, 0, ver)


def check_shared_asset_versions(pages):
    """Fail when one local asset is loaded with different ?v= values.

    A tag with no ?v= counts as its own value, so a page that loads
    /coast.css while others load /coast.css?v=6 is reported too.
    """
    seen = {}
    for path in pages:
        page = rel(path)
        for url, line in page_refs(path):
            parsed = resolve_page_asset(page, url)
            if not parsed:
                continue
            asset, ver = parsed
            if not asset.endswith((".css", ".js", ".mjs")):
                continue
            seen.setdefault(asset, {}).setdefault(ver, []).append(
                "%s:%d" % (page, line)
            )
    mismatches = []
    for asset in sorted(seen):
        groups = seen[asset]
        if len(groups) <= 1:
            continue
        detail = []
        for ver in sorted(groups, key=version_sort_key):
            shown = "v=%s" % ver if ver is not None else "no ?v="
            detail.append("%s on %s" % (shown, ", ".join(groups[ver])))
        mismatches.append("%s versions differ: %s" % (asset, "; ".join(detail)))
    return mismatches


def git_run(*args):
    return subprocess.run(
        ["git"] + list(args),
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
    )


def git_show(rev, path):
    result = git_run("show", "%s:%s" % (rev, path))
    if result.returncode != 0:
        return None
    return result.stdout


def working_text(path):
    full = os.path.join(ROOT, path.replace("/", os.sep))
    if not os.path.isfile(full):
        return None
    return read(full)


def html_shell_keys(text, shell_assets):
    keys = {}
    if not text:
        return keys
    for url in urls_from_html(text):
        parsed = split_asset(url)
        if not parsed:
            continue
        asset, ver = parsed
        asset = normalize_asset_path(asset)
        if asset not in shell_assets:
            continue
        keys[asset] = ver
    return keys


def skip_cache_check(message):
    print(message)
    return 0


def check_cache_bump(base_ref):
    """Fail when SHELL files, ?v= keys, or sw.js changed and CACHE is not ahead of base."""
    probe = git_run("rev-parse", "--verify", base_ref)
    if probe.returncode != 0:
        return skip_cache_check(
            "CACHE bump check skipped: base %s is missing." % base_ref
        )

    head = git_run("rev-parse", "--verify", "HEAD")
    if head.returncode != 0:
        return skip_cache_check(
            "CACHE bump check skipped: first commit or no HEAD."
        )

    merge = git_run("merge-base", base_ref, "HEAD")
    if merge.returncode != 0:
        return skip_cache_check(
            "CACHE bump check skipped: no merge-base with %s (first commit)."
            % base_ref
        )
    merge_base = merge.stdout.strip()

    diff = git_run("diff", "--name-only", "%s...HEAD" % merge_base)
    if diff.returncode != 0:
        return skip_cache_check(
            "CACHE bump check skipped: could not diff %s...HEAD." % merge_base
        )
    changed = [path for path in diff.stdout.splitlines() if path]
    if not changed:
        return skip_cache_check(
            "CACHE bump check skipped: no changes against %s." % base_ref
        )

    head_sw = working_text("sw.js") or git_show("HEAD", "sw.js") or ""
    base_sw_at_merge = git_show(merge_base, "sw.js") or ""
    tip_sw = git_show(base_ref, "sw.js") or ""

    shell_files = shell_files_from_text(head_sw) | shell_files_from_text(base_sw_at_merge)
    shell_assets = set()
    for entry in parse_shell_entries(head_sw) + parse_shell_entries(base_sw_at_merge):
        parsed = split_asset(entry)
        if parsed:
            shell_assets.add(normalize_asset_path(parsed[0]))

    changed_shell_files = sorted(path for path in changed if path in shell_files)

    changed_keys = []
    merge_shell_keys = shell_versions_from_text(base_sw_at_merge)
    head_shell_keys = shell_versions_from_text(head_sw)
    for asset in sorted(set(merge_shell_keys) | set(head_shell_keys)):
        old = merge_shell_keys.get(asset)
        new = head_shell_keys.get(asset)
        if old != new:
            changed_keys.append(
                "sw.js SHELL %s?v=%s -> %s?v=%s" % (
                    asset,
                    old if old is not None else "(none)",
                    asset,
                    new if new is not None else "(none)",
                )
            )

    for path in changed:
        if not path.endswith(".html"):
            continue
        old_keys = html_shell_keys(git_show(merge_base, path), shell_assets)
        new_keys = html_shell_keys(working_text(path) or git_show("HEAD", path), shell_assets)
        for asset in sorted(set(old_keys) | set(new_keys)):
            old = old_keys.get(asset)
            new = new_keys.get(asset)
            if old != new:
                changed_keys.append(
                    "%s %s?v=%s -> %s?v=%s" % (
                        path,
                        asset,
                        old if old is not None else "(none)",
                        asset,
                        new if new is not None else "(none)",
                    )
                )

    sw_changed = ("sw.js" in changed) or (head_sw != base_sw_at_merge)

    if not changed_shell_files and not changed_keys and not sw_changed:
        print(
            "CACHE bump check passed: no SHELL files or ?v= keys changed against %s."
            % base_ref
        )
        return 0

    main_cache = parse_cache_version(tip_sw)
    pr_cache = parse_cache_version(head_sw)
    if (
        main_cache is not None
        and pr_cache is not None
        and pr_cache > main_cache
    ):
        print(
            "CACHE bump check passed: PR CACHE %s is greater than %s CACHE %s."
            % (cache_label(pr_cache), base_ref, cache_label(main_cache))
        )
        return 0

    next_version = 1 if main_cache is None else main_cache + 1
    print("CACHE bump required.")
    if sw_changed:
        print(
            "  sw.js changed against %s; CACHE must be strictly greater "
            "than %s CACHE."
            % (base_ref, base_ref)
        )
    if changed_shell_files:
        print("  changed SHELL files: %s" % ", ".join(changed_shell_files))
    if changed_keys:
        print("  changed ?v= keys:")
        for line in changed_keys:
            print("    " + line)
    print("  %s CACHE: %s" % (base_ref, cache_label(main_cache)))
    print("  PR CACHE: %s" % cache_label(pr_cache))
    if pr_cache is None:
        print("  PR sw.js is missing a numeric CACHE (mondo-shell-vN).")
    elif main_cache is None:
        print("  %s sw.js is missing a numeric CACHE (mondo-shell-vN)." % base_ref)
    elif pr_cache == main_cache:
        print(
            "  PR CACHE %s is equal to %s CACHE; it must be strictly greater."
            % (cache_label(pr_cache), base_ref)
        )
    elif pr_cache < main_cache:
        print(
            "  PR CACHE %s is behind %s CACHE %s; it must be strictly greater."
            % (cache_label(pr_cache), base_ref, cache_label(main_cache))
        )
    print(
        "  Run python3 ops/bump_asset_version.py and bump CACHE to v%d."
        % next_version
    )
    return 1


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Check sw.js SHELL cache-bust versions, and optionally CACHE vs a base ref."
    )
    parser.add_argument(
        "--base",
        default=None,
        help="git ref whose CACHE version a SHELL- or sw.js-changing PR must exceed, e.g. origin/main",
    )
    return parser.parse_args(argv)


def run_page_checks():
    versions = shell_versions()
    pages = html_files()
    mismatches = check_shell_against_pages(versions, pages)
    mismatches.extend(check_shell_versions(pages))
    mismatches.extend(check_shared_asset_versions(pages))
    if mismatches:
        print("Asset version mismatches:")
        for line in mismatches:
            print("  " + line)
        return 1
    print(
        "Asset versions match sw.js SHELL, shell.js/shell.css agree on every page, "
        "and every shared CSS/JS asset uses one ?v= value."
    )
    return 0


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    code = run_page_checks()
    if args.base:
        cache_code = check_cache_bump(args.base)
        if cache_code:
            code = cache_code
    return code


if __name__ == "__main__":
    sys.exit(main())
