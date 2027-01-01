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

Unversioned references: every same-origin .css, .js or .mjs reference must
carry a non-empty ?v= key, because _headers caching ignores query strings and
a file requested without ?v= would share the long-lived cache entry of the
versioned URL. Checked references:
  - <script src> and <link href> tags in every published .html file
  - quoted strings in published .js/.css files (and inline scripts in HTML)
    that resolve to a file in the repo, such as URLs built by
    firebase-boot.js, asset loaders, import/import() specifiers, and the
    sw.js SHELL precache list
Directories that are not published (.assetsignore) and vendored library
folders (vendor/) are not scanned as sources. Allowlist:
  - /sw.js: the service worker script is registered by URL and browsers
    re-fetch it on update checks; _headers serves it max-age=0,
    must-revalidate. A ?v= would change the registration URL.
  - CommonJS require('./x.js') in Node-only scripts (tidepool/bot.js).
  - firebase-boot.js fail('appcheck.js'): an error label, not a URL.

Version consistency: every reference to a published CSS/JS file, whether in
HTML, a JS string, or sw.js SHELL, resolves relative to its source and must use
the same ?v= key. With --base, every reference to a published CSS/JS file whose
content differs from the merge-base must have a ?v= greater than every ?v= that
file used on the merge-base.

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



# --- Unversioned same-origin CSS/JS references -------------------------------

import posixpath

# Top-level paths listed in .assetsignore are not published.
UNPUBLISHED_DIRS = {
    ".git", ".wrangler", "node_modules", ".github", "archive", "ops", "scripts",
    "workers", "tests", "research", "paper-trading",
}
JS_STRING_RE = re.compile(
    r"""(['"`])([^'"`\s]*?\.(?:js|mjs|css))(\?[^'"`\s]*)?\1"""
)
CSS_JS_SUFFIXES = (".css", ".js", ".mjs")

# (site path, reason). Keep this short; every entry needs a reason.
UNVERSIONED_ALLOWLIST = {
    "/sw.js": (
        "service worker script: registered by URL, re-fetched by the browser on "
        "update checks, and served max-age=0, must-revalidate"
    ),
}
# Source files that run only under Node (never loaded by a page).
NODE_ONLY_SOURCES = {
    "tidepool/bot.js": "Node CLI bot (node tidepool/bot.js); not loaded by any page",
}
# (source file, exact string, reason) for strings that name a file but are not URLs.
NON_URL_STRINGS = {
    ("firebase-boot.js", "appcheck.js"): "argument of fail(): an error label, not a URL",
}


def is_vendored(rel_path):
    return "vendor" in rel_path.split("/")[:-1]


def published_sources(suffixes):
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [name for name in dirnames if name not in UNPUBLISHED_DIRS]
        for name in filenames:
            if name.endswith(suffixes):
                full = os.path.join(dirpath, name)
                if not is_vendored(rel(full)):
                    found.append(full)
    return sorted(found)


def has_version_key(query):
    for item in query.split("&"):
        if item.startswith("v=") and len(item) > 2:
            return True
    return False


def resolve_reference(source_rel, url):
    """Resolve a local URL against the source file to a site path, or None if external."""
    if not url or url.startswith(("http://", "https://", "//", "data:", "blob:")):
        return None
    clean = url.split("#", 1)[0]
    path_part, _sep, query = clean.partition("?")
    if not path_part.endswith(CSS_JS_SUFFIXES):
        return None
    if path_part.startswith("/"):
        joined = path_part
    else:
        folder = posixpath.dirname(source_rel)
        joined = "/" + (folder + "/" if folder else "") + path_part
    return normalize_asset_path(joined), query


def html_tag_references(path):
    page = rel(path)
    parser = TagParser()
    parser.feed(read(path))
    for url, line in parser.located:
        resolved = resolve_reference(page, url)
        if resolved:
            yield line, url, resolved


def string_references(path):
    source = rel(path)
    for line_no, line in enumerate(read(path).split("\n"), 1):
        for match in JS_STRING_RE.finditer(line):
            url = match.group(2) + (match.group(3) or "")
            resolved = resolve_reference(source, url)
            if not resolved:
                continue
            site_path = resolved[0]
            # Only strings that name a real repo file count as references.
            if not os.path.isfile(os.path.join(ROOT, site_path.lstrip("/"))):
                continue
            if source in NODE_ONLY_SOURCES and re.search(r"\brequire\s*\(", line):
                continue
            if (source, match.group(2)) in NON_URL_STRINGS:
                continue
            yield line_no, url, resolved


def check_unversioned_references():
    problems = []
    sources = []
    for path in published_sources((".html",)):
        sources.append((path, list(html_tag_references(path)) + list(string_references(path))))
    for path in published_sources((".js", ".mjs", ".css")):
        sources.append((path, list(string_references(path))))
    for path, refs in sources:
        source = rel(path)
        seen = set()
        for line, url, (site_path, query) in refs:
            if (line, url) in seen:
                continue
            seen.add((line, url))
            if has_version_key(query):
                continue
            if site_path in UNVERSIONED_ALLOWLIST:
                continue
            problems.append("%s:%d loads %s without ?v=" % (source, line, url))
    return problems


def run_unversioned_check():
    problems = check_unversioned_references()
    if problems:
        print("Unversioned same-origin CSS/JS references (add ?v=N, or bump with ops/bump_asset_version.py):")
        for line in problems:
            print("  " + line)
        return 1
    print("Every same-origin CSS/JS reference in published HTML and JS carries a ?v= key.")
    return 0


def query_version(query):
    for item in query.split("&"):
        if item.startswith("v=") and len(item) > 2:
            return item[2:]
    return None


def local_reference_url(url):
    """Treat absolute URLs for this site as local paths."""
    for prefix in ("https://mondosupreme.com/", "https://www.mondosupreme.com/"):
        if url and url.startswith(prefix):
            return "/" + url[len(prefix):]
    return url


def excluded_source(source):
    parts = source.split("/")
    return any(part in UNPUBLISHED_DIRS for part in parts[:-1])


def references_in_text(source, text, exists):
    """Yield (line, url, resolved asset, version) for one source's CSS/JS references."""
    if source == "sw.js":
        block = SHELL_RE.search(text or "")
        if block:
            first_line = text[:block.start(1)].count("\n") + 1
            for match in ENTRY_RE.finditer(block.group(1)):
                url = match.group(1)
                resolved = resolve_reference(source, local_reference_url(url))
                if resolved:
                    line = first_line + block.group(1)[:match.start()].count("\n")
                    yield line, url, resolved[0], query_version(resolved[1])

    if source.endswith(".html"):
        parser = TagParser()
        parser.feed(text or "")
        for url, line in parser.located:
            resolved = resolve_reference(source, local_reference_url(url))
            if resolved:
                yield line, url, resolved[0], query_version(resolved[1])

    for line_no, line in enumerate((text or "").split("\n"), 1):
        if ".js" not in line and ".css" not in line and ".mjs" not in line:
            continue
        for match in JS_STRING_RE.finditer(line):
            url = match.group(2) + (match.group(3) or "")
            resolved = resolve_reference(source, local_reference_url(url))
            if not resolved or not exists(resolved[0].lstrip("/")):
                continue
            if source in NODE_ONLY_SOURCES and re.search(r"\brequire\s*\(", line):
                continue
            if (source, match.group(2)) in NON_URL_STRINGS:
                continue
            yield line_no, url, resolved[0], query_version(resolved[1])


def collect_reference_groups():
    """Map each site asset path to its references across published HTML, JS, CSS and sw.js."""
    groups = {}
    def exists(path):
        return os.path.isfile(os.path.join(ROOT, path.replace("/", os.sep)))
    for path in published_sources((".html", ".js", ".mjs", ".css")):
        try:
            text = read(path)
        except UnicodeDecodeError:
            continue
        source = rel(path)
        seen = set()
        for line, url, asset, ver in references_in_text(source, text, exists):
            key = (line, url)
            if key in seen:
                continue
            seen.add(key)
            groups.setdefault(asset, []).append(
                {"source": source, "line": line, "url": url, "version": ver}
            )
    return groups


def shown_version(ver):
    return "v=%s" % ver if ver is not None else "no ?v="


def check_resolved_consistency(groups):
    """Every reference, including sw.js SHELL entries, must use one ?v= per file."""
    problems = []
    for asset in sorted(groups):
        if asset in UNVERSIONED_ALLOWLIST:
            continue
        by_version = {}
        for ref in groups[asset]:
            by_version.setdefault(ref["version"], []).append(
                "%s:%d" % (ref["source"], ref["line"])
            )
        if len(by_version) > 1:
            detail = "; ".join(
                "%s on %s" % (shown_version(ver), ", ".join(by_version[ver]))
                for ver in sorted(by_version, key=version_sort_key)
            )
            problems.append("%s references (including sw.js SHELL and JS) differ: %s" % (asset, detail))
    return problems


def version_increased(new, old_versions):
    """True when new is present and greater than every version used on the base."""
    if new is None or new == "":
        return False
    for old in old_versions:
        if old is None or old == "":
            continue
        if new == old:
            return False
        if old.isdigit():
            if not new.isdigit() or int(new) <= int(old):
                return False
    return True


def check_changed_asset_versions(base_ref, groups=None):
    """Fail when a changed published CSS/JS file has any reference that was not bumped."""
    probe = git_run("rev-parse", "--verify", base_ref)
    head = git_run("rev-parse", "--verify", "HEAD")
    if probe.returncode != 0 or head.returncode != 0:
        return 0
    merge = git_run("merge-base", base_ref, "HEAD")
    if merge.returncode != 0:
        return 0
    merge_base = merge.stdout.strip()

    changed = set()
    for diff_args in (
        ("diff", "--name-only", "-z", "--no-renames", merge_base + "...HEAD"),
        ("diff", "--name-only", "-z", "--no-renames", "HEAD"),
    ):
        diff = git_run(*diff_args)
        if diff.returncode != 0:
            print("Could not compare changed CSS/JS files against %s." % base_ref)
            return 1
        changed.update(path for path in diff.stdout.split("\0") if path)

    assets = []
    for path in sorted(changed):
        if not path.endswith(CSS_JS_SUFFIXES) or excluded_source(path):
            continue
        if "/" + path in UNVERSIONED_ALLOWLIST:
            continue
        full = os.path.join(ROOT, path.replace("/", os.sep))
        if not os.path.isfile(full):
            continue  # deleted
        old = subprocess.run(
            ["git", "show", "%s:%s" % (merge_base, path)],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        if old.returncode != 0:
            continue  # new file: no earlier cached version
        with open(full, "rb") as fh:
            if fh.read() != old.stdout:
                assets.append(path)
    if not assets:
        print("Changed CSS/JS versions: no changed published CSS/JS files against %s." % base_ref)
        return 0

    tree = git_run("ls-tree", "-r", "--name-only", "-z", merge_base)
    if tree.returncode != 0:
        print("Could not list files at %s." % merge_base)
        return 1
    base_files = set(path for path in tree.stdout.split("\0") if path)

    # Only read base sources that mention one of the changed file names.
    grep_args = ["grep", "-l", "-z", "-F"]
    for name in sorted(set(os.path.basename(path) for path in assets)):
        grep_args.extend(["-e", name])
    grep_args.append(merge_base)
    found = git_run(*grep_args)
    if found.returncode not in (0, 1):
        print("Could not read base references at %s." % merge_base)
        return 1

    base_versions = dict(("/" + path, set()) for path in assets)
    for item in found.stdout.split("\0"):
        if not item:
            continue
        source = item.split(":", 1)[1] if item.startswith(merge_base + ":") else item
        if not source.endswith((".html", ".js", ".mjs", ".css")):
            continue
        if excluded_source(source) or is_vendored(source):
            continue
        text = git_show(merge_base, source)
        if text is None:
            continue
        for _line, _url, asset, ver in references_in_text(
            source, text, lambda path: path in base_files
        ):
            if asset in base_versions:
                base_versions[asset].add(ver)

    if groups is None:
        groups = collect_reference_groups()
    problems = []
    for path in assets:
        asset = "/" + path
        old_versions = base_versions[asset]
        for ref in groups.get(asset, []):
            if not version_increased(ref["version"], old_versions):
                old_shown = ", ".join(
                    shown_version(v) for v in sorted(old_versions, key=version_sort_key)
                ) or "none"
                problems.append(
                    "%s:%d loads %s; %s changed against %s, whose references used %s. "
                    "Every reference must increase its ?v=."
                    % (ref["source"], ref["line"], ref["url"], path, base_ref, old_shown)
                )
    if problems:
        print("Changed CSS/JS files with references that were not bumped:")
        for line in problems:
            print("  " + line)
        return 1
    print("Changed CSS/JS versions: every reference to a changed file increased its ?v=.")
    return 0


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
    else:
        print(
            "Asset versions match sw.js SHELL, shell.js/shell.css agree on every page, "
            "and every shared CSS/JS asset uses one ?v= value."
        )
    unversioned = run_unversioned_check()
    consistency = check_resolved_consistency(collect_reference_groups())
    if consistency:
        print("Inconsistent CSS/JS versions across pages, scripts, and sw.js SHELL:")
        for line in consistency:
            print("  " + line)
    else:
        print("Pages, scripts, and sw.js SHELL use one ?v= per CSS/JS file.")
    return 1 if (mismatches or unversioned or consistency) else 0


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    code = run_page_checks()
    if args.base:
        cache_code = check_cache_bump(args.base)
        changed_code = check_changed_asset_versions(args.base)
        if cache_code or changed_code:
            code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
