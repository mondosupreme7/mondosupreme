#!/usr/bin/env python3
"""Check cache-bust versions in sw.js SHELL against the live HTML tags.

Python 3 standard library only.

  python3 ops/check_asset_versions.py

Exit 0 when every check passes, 1 when any mismatch is found.
"""
from __future__ import print_function

import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELL_RE = re.compile(r"var\s+SHELL\s*=\s*\[(.*?)\];", re.S)
ENTRY_RE = re.compile(r"""['"]([^'"]+)['"]""")
ASSET_RE = re.compile(r"^(?P<path>/[^?]+)\?v=(?P<ver>[^&]+)$")


class TagParser(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self)
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("script", "link"):
            return
        data = dict(attrs)
        url = data.get("src") or data.get("href")
        if url:
            self.urls.append(url)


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


def page_urls(path):
    parser = TagParser()
    parser.feed(read(path))
    return parser.urls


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
    cruises_notes = []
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
                line = "%s loads %s?v=%s; sw.js SHELL has %s?v=%s" % (
                    page, asset, shown, asset, expected
                )
                if is_cruises(page):
                    cruises_notes.append(line)
                else:
                    mismatches.append(line)
    return mismatches, cruises_notes


def check_shell_versions(pages):
    mismatches = []
    seen = {"/shell.js": {}, "/shell.css": {}}
    for path in pages:
        page = rel(path)
        if is_cruises(page):
            continue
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
        mismatches.append("%s versions differ outside /cruises/: %s" % (asset, "; ".join(detail)))
    return mismatches


def main():
    versions = shell_versions()
    pages = html_files()
    mismatches, cruises_notes = check_shell_against_pages(versions, pages)
    mismatches.extend(check_shell_versions(pages))
    if cruises_notes:
        print("info (cruises pinned, ignored):")
        for line in cruises_notes:
            print("  " + line)
    if mismatches:
        print("Asset version mismatches:")
        for line in mismatches:
            print("  " + line)
        return 1
    print("Asset versions match sw.js SHELL, and shell.js/shell.css agree outside /cruises/.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
