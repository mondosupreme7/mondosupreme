#!/usr/bin/env python3
"""Bump cache-bust ?v= query keys for one asset across the site.

Python 3 standard library only.

  python3 ops/bump_asset_version.py shell.js [--to N] [--exclude cruises/] [--dry-run]

Finds every reference to the asset under any path prefix in .html, .js and .css
files (for example /shell.js?v=38, ../shell.js?v=38 and shell.js?v=38) and sets
the version to N, or to the current max + 1 if N is omitted.

If the asset is listed in sw.js SHELL, that entry is updated too and CACHE
('mondo-shell-vK') is bumped to vK+1.

Prints every file it changed, then runs ops/check_asset_versions.py and exits
non-zero if that check fails. Never writes outside the repo, and never changes
the asset file's own content.

Matching follows ops/check_asset_versions.py: skip http(s), protocol-relative
and data: URLs; strip a URL hash; strip a leading ./; read ?v= up to the next
&. Pass --exclude cruises/ to leave those files unchanged.
"""
from __future__ import print_function

import argparse
import os
import re
import subprocess
import sys

OPS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(OPS_DIR)
if OPS_DIR not in sys.path:
    sys.path.insert(0, OPS_DIR)

import check_asset_versions as checker  # noqa: E402

SKIP_DIRS = {".git", "node_modules"}
SCAN_SUFFIXES = (".html", ".js", ".css")
CACHE_RE = re.compile(r"(var\s+CACHE\s*=\s*['\"])mondo-shell-v(\d+)(['\"])")
INT_RE = re.compile(r"^[0-9]+$")
URL_STOP = set(" \t\r\n'\"<>()")


def die(message, code=1):
    print(message, file=sys.stderr)
    return code


def posix_rel(path, root):
    return os.path.relpath(path, root).replace(os.sep, "/")


def inside_root(path, root):
    root_real = os.path.realpath(root)
    try:
        real = os.path.realpath(path)
    except OSError:
        return False
    return real == root_real or real.startswith(root_real + os.sep)


def normalize_asset(name):
    clean = (name or "").strip().replace("\\", "/")
    if clean.startswith("./"):
        clean = clean[2:]
    clean = clean.lstrip("/")
    if not clean or clean.endswith("/") or ".." in clean.split("/"):
        raise ValueError("asset must be a repo-relative file path")
    return clean


def normalize_exclude(value):
    clean = (value or "").strip().replace("\\", "/")
    if clean.startswith("./"):
        clean = clean[2:]
    clean = clean.lstrip("/")
    if clean.endswith("/"):
        clean = clean[:-1]
    if not clean or ".." in clean.split("/"):
        raise ValueError("exclude path must stay inside the repo")
    return clean


def is_excluded(rel_path, excludes):
    page = rel_path.replace("\\", "/")
    for prefix in excludes:
        if prefix == "cruises":
            if checker.is_cruises(page):
                return True
            continue
        if page == prefix or page.startswith(prefix + "/"):
            return True
    return False


def url_path(url):
    """Return the path portion using the same skips as the checker."""
    if not url or url.startswith(("http://", "https://", "//", "data:")):
        return None
    clean = url.split("#", 1)[0]
    if clean.startswith("./"):
        clean = clean[2:]
    return clean.split("?", 1)[0]


def path_matches_asset(path, asset):
    if not path:
        return False
    trimmed = path[2:] if path.startswith("./") else path
    if trimmed.startswith("/"):
        trimmed = trimmed[1:]
    parts = [part for part in trimmed.split("/") if part and part != "."]
    parts = [part for part in parts if part != ".."]
    if not parts:
        return False
    asset_parts = asset.split("/")
    if len(parts) < len(asset_parts):
        return False
    return parts[-len(asset_parts):] == asset_parts


def parse_ref(url):
    """Split a local ?v= URL into (path, version), agreeing with the checker."""
    if not url or url.startswith(("http://", "https://", "//", "data:")):
        return None
    clean = url.split("#", 1)[0]
    marker = clean.find("?v=")
    if marker < 0:
        return None
    path_part = clean[:marker]
    version = clean[marker + 3:].split("&", 1)[0]
    if not path_part or version == "":
        return None
    path = url_path(path_part)
    if path is None:
        return None
    return path, version


def iter_scan_files(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            name for name in dirnames
            if name not in SKIP_DIRS and not os.path.islink(os.path.join(dirpath, name))
        ]
        if not inside_root(dirpath, root):
            dirnames[:] = []
            continue
        for name in filenames:
            if not name.endswith(SCAN_SUFFIXES):
                continue
            full = os.path.join(dirpath, name)
            if os.path.islink(full) or not inside_root(full, root):
                continue
            found.append(full)
    return sorted(found)


def read(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def write(path, text, root):
    if not inside_root(path, root):
        raise RuntimeError("refusing to write outside the repo: %s" % path)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def find_refs(text, asset, source=None):
    """Linear scan for local asset?v= refs. Safe on multi-megabyte vendor JS."""
    refs = []
    start = 0
    while True:
        idx = text.find("?v=", start)
        if idx < 0:
            break
        i = idx
        while i > 0 and text[i - 1] not in URL_STOP:
            i -= 1
        j = idx + 3
        while j < len(text) and text[j] not in URL_STOP and text[j] not in "&#":
            j += 1
        url = text[i:j]
        parsed = parse_ref(url)
        matched = bool(parsed and path_matches_asset(parsed[0], asset))
        if parsed and not matched and source is not None:
            resolved = checker.resolve_reference(source, url)
            matched = bool(resolved and resolved[0] == "/" + asset)
        if matched:
            refs.append((i, j, url, parsed[1]))
        start = idx + 3
    return refs


def replace_refs(text, asset, new_version, source=None):
    pieces = []
    last = 0
    changed = False
    target = str(new_version)
    for start, end, url, version in find_refs(text, asset, source):
        pieces.append(text[last:start])
        if version == target:
            pieces.append(url)
        else:
            marker = url.find("?v=")
            rest = url[marker + 3:]
            amp = rest.find("&")
            suffix = rest[amp:] if amp >= 0 else ""
            pieces.append(url[:marker] + "?v=" + target + suffix)
            changed = True
        last = end
    pieces.append(text[last:])
    return "".join(pieces), changed


def collect_versions(root, asset, asset_file, excludes, include_excluded):
    versions = []
    files = []
    asset_real = os.path.realpath(asset_file) if asset_file else None
    for path in iter_scan_files(root):
        rel = posix_rel(path, root)
        if asset_real and os.path.realpath(path) == asset_real:
            continue
        if not include_excluded and is_excluded(rel, excludes):
            continue
        text = read(path)
        refs = find_refs(text, asset, rel)
        if refs:
            files.append((path, rel, text, refs))
            versions.extend(ver for _s, _e, _u, ver in refs)
    return files, versions


def shell_versions_at(root):
    sw_path = os.path.join(root, "sw.js")
    if not os.path.isfile(sw_path):
        return {}, None
    text = read(sw_path)
    block = checker.SHELL_RE.search(text)
    if not block:
        raise RuntimeError("sw.js SHELL array not found")
    versions = {}
    for entry in checker.ENTRY_RE.findall(block.group(1)):
        parsed = checker.split_asset(entry)
        if parsed:
            versions[parsed[0]] = parsed[1]
    return versions, text


def shell_entry_for(asset, versions_map):
    key = "/" + asset
    if key in versions_map:
        return key
    for listed in versions_map:
        listed_path = listed.lstrip("/")
        if listed_path == asset or listed_path.endswith("/" + asset):
            return listed
    return None


def bump_shell(sw_text, shell_key, new_version):
    block = checker.SHELL_RE.search(sw_text)
    if not block:
        raise RuntimeError("sw.js SHELL array not found")
    inner = block.group(1)
    updated_inner = inner
    found = False
    for entry in checker.ENTRY_RE.findall(inner):
        parsed = checker.split_asset(entry)
        if not parsed:
            continue
        path, _ver = parsed
        if path != shell_key:
            continue
        found = True
        if "?v=" in entry:
            new_entry = re.sub(r"\?v=[^&]+", "?v=%s" % new_version, entry, count=1)
        else:
            new_entry = entry + "?v=%s" % new_version
        if new_entry != entry:
            updated_inner = updated_inner.replace(entry, new_entry, 1)
    if not found:
        raise RuntimeError("sw.js SHELL entry for %s not found" % shell_key)
    new_text = sw_text[:block.start(1)] + updated_inner + sw_text[block.end(1):]
    cache = CACHE_RE.search(new_text)
    if not cache:
        raise RuntimeError("sw.js CACHE 'mondo-shell-vK' not found")
    next_cache = int(cache.group(2)) + 1
    new_text = CACHE_RE.sub(
        r"\g<1>mondo-shell-v%d\g<3>" % next_cache, new_text, count=1
    )
    return new_text, next_cache


def next_version(versions, explicit):
    if explicit is not None:
        if explicit < 0:
            raise ValueError("--to must be a non-negative integer")
        return explicit
    numeric = [int(ver) for ver in versions if INT_RE.match(str(ver))]
    if not numeric:
        raise ValueError("no numeric ?v= versions found; pass --to N")
    return max(numeric) + 1


def resolve_asset_file(root, asset):
    candidate = os.path.join(root, asset.replace("/", os.sep))
    if os.path.isfile(candidate) and inside_root(candidate, root):
        return candidate
    # Basename form such as shell.js: use a unique matching file when present.
    if "/" not in asset:
        hits = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [name for name in dirnames if name not in SKIP_DIRS]
            if asset in filenames:
                full = os.path.join(dirpath, asset)
                if inside_root(full, root) and not os.path.islink(full):
                    hits.append(full)
        if len(hits) == 1:
            return hits[0]
    return None


def plan(root, asset, new_version, excludes):
    asset_file = resolve_asset_file(root, asset)
    files, _versions = collect_versions(
        root, asset, asset_file, excludes, include_excluded=False
    )
    planned = []
    for path, rel, text, _refs in files:
        updated, changed = replace_refs(text, asset, new_version, rel)
        if changed:
            planned.append((path, rel, updated))

    versions_map, sw_text = shell_versions_at(root)
    shell_key = shell_entry_for(asset, versions_map) if versions_map else None
    if shell_key and sw_text is not None:
        new_sw, _cache = bump_shell(sw_text, shell_key, new_version)
        if new_sw != sw_text:
            planned = [item for item in planned if item[1] != "sw.js"]
            planned.append((os.path.join(root, "sw.js"), "sw.js", new_sw))
    planned.sort(key=lambda item: item[1])
    return planned, asset_file, shell_key


def run_checker(root):
    script = os.path.join(root, "ops", "check_asset_versions.py")
    if not os.path.isfile(script):
        print("ops/check_asset_versions.py not found", file=sys.stderr)
        return 1
    result = subprocess.run(
        [sys.executable, script],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
    )
    if result.stdout:
        sys.stdout.write(result.stdout)
        if not result.stdout.endswith("\n"):
            sys.stdout.write("\n")
    if result.stderr:
        sys.stderr.write(result.stderr)
    return result.returncode


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Bump cache-bust ?v= query keys for one asset."
    )
    parser.add_argument("asset", help="asset path, e.g. shell.js or recipes/styles.css")
    parser.add_argument("--to", type=int, dest="to_version", default=None,
                        help="set this version instead of current max + 1")
    parser.add_argument("--exclude", action="append", default=[],
                        help="repo-relative prefix to leave unchanged, e.g. cruises/")
    parser.add_argument("--dry-run", action="store_true",
                        help="print files that would change without writing")
    return parser.parse_args(argv)


def main(argv=None, root=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    root = os.path.abspath(root or ROOT)
    try:
        asset = normalize_asset(args.asset)
        excludes = [normalize_exclude(item) for item in args.exclude]
    except ValueError as exc:
        return die(str(exc))

    asset_file = resolve_asset_file(root, asset)
    _files, versions = collect_versions(
        root, asset, asset_file, excludes, include_excluded=True
    )
    try:
        versions_map, _sw_text = shell_versions_at(root)
    except RuntimeError as exc:
        return die(str(exc))
    for listed, ver in versions_map.items():
        if ver is None:
            continue
        listed_path = listed.lstrip("/")
        if listed_path == asset or listed_path.endswith("/" + asset) or path_matches_asset(listed, asset):
            versions.append(ver)

    try:
        target = next_version(versions, args.to_version)
        planned, asset_file, _shell_key = plan(root, asset, target, excludes)
    except (ValueError, RuntimeError) as exc:
        return die(str(exc))

    if not planned:
        print("No files changed.")
    for _path, rel, _text in planned:
        print(rel)

    if not args.dry_run:
        originals = {}
        try:
            for path, rel, text in planned:
                if asset_file and os.path.realpath(path) == os.path.realpath(asset_file):
                    return die("refusing to change asset file content: %s" % rel)
                originals[path] = read(path)
                write(path, text, root)
        except (OSError, RuntimeError) as exc:
            for path, old in originals.items():
                try:
                    write(path, old, root)
                except (OSError, RuntimeError):
                    pass
            return die(str(exc))

    return run_checker(root)


if __name__ == "__main__":
    sys.exit(main())
