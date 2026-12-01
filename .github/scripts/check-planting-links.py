#!/usr/bin/env python3
"""Check source and seed URLs in planting/plants.json.

Collects sources[].url and crops[].seed.url. 404, 410, and DNS failures
are broken. 403, 429, and timeouts are treated as OK, because seed sites
often block bots. Other errors are reported but not treated as broken.
Uses a browser user agent and follows redirects. No third-party packages.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import socket
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "planting" / "plants.json"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
TIMEOUT_SECONDS = 15
WORKERS = 4

# Only these count as a failed check.
BROKEN_CODES = {404, 410}


def collect(path: Path) -> list[tuple[str, str]]:
    data = json_load(path)
    items: list[tuple[str, str]] = []
    for source in data.get("sources") or []:
        if not isinstance(source, dict):
            continue
        url = source.get("url")
        if isinstance(url, str) and url:
            title = source.get("title") or url
            items.append((f"Source: {title}", url))
    for crop in data.get("crops") or []:
        if not isinstance(crop, dict):
            continue
        seed = crop.get("seed")
        if not isinstance(seed, dict):
            continue
        url = seed.get("url")
        if isinstance(url, str) and url:
            name = crop.get("name") or "unknown crop"
            variety = seed.get("variety")
            label = f"Seed: {name}" + (f" ({variety})" if variety else "")
            items.append((label, url))
    return items


def json_load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top level must be an object")
    return data


def classify(status: str | int) -> str:
    if status in BROKEN_CODES or (isinstance(status, str) and status.startswith("DNS failure")):
        return "broken"
    if status in {403, 429} or status == "timeout":
        return "ok"
    if isinstance(status, int) and 200 <= status < 400:
        return "ok"
    return "ok"


def probe(url: str) -> str | int:
    if not url.startswith(("http://", "https://")):
        return "DNS failure (not an http(s) URL)"
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )
    try:
        with opener.open(req, timeout=TIMEOUT_SECONDS) as resp:
            return int(getattr(resp, "status", None) or resp.getcode())
    except socket.timeout:
        return "timeout"
    except TimeoutError:
        return "timeout"
    except socket.gaierror as exc:
        return f"DNS failure ({exc})"
    except urllib.error.HTTPError as exc:
        # Redirect codes here mean a loop after cookies were applied, not a missing page.
        return int(exc.code)
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, (socket.timeout, TimeoutError)):
            return "timeout"
        if isinstance(reason, socket.gaierror):
            return f"DNS failure ({reason})"
        text = str(reason).lower()
        if "timed out" in text or "timeout" in text:
            return "timeout"
        if any(
            needle in text
            for needle in (
                "name or service not known",
                "nodename nor servname",
                "temporary failure in name resolution",
                "getaddrinfo",
                "name resolution",
            )
        ):
            return f"DNS failure ({reason})"
        return f"error: {reason}"
    except Exception as exc:
        text = str(exc).lower()
        if "timed out" in text or "timeout" in text:
            return "timeout"
        return f"error: {exc}"


def check_all(items: list[tuple[str, str]]) -> list[tuple[str, str, str | int, str]]:
    # Probe each unique URL once, then apply the result to every label.
    unique = list(dict.fromkeys(url for _, url in items))
    statuses: dict[str, str | int] = {}
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(probe, url): url for url in unique}
        for future in as_completed(futures):
            url = futures[future]
            statuses[url] = future.result()
    results = []
    for label, url in items:
        status = statuses[url]
        results.append((label, url, status, classify(status)))
    return results


def format_status(status: str | int) -> str:
    return str(status)


def render_markdown(results: list[tuple[str, str, str | int, str]]) -> str:
    broken = [row for row in results if row[3] == "broken"]
    lines = [
        "The monthly planting link check found broken URLs in `planting/plants.json`.",
        "",
        "404, 410, and DNS failures are treated as broken. 403, 429, and timeouts are ignored because seed sites often block bots.",
        "",
        "| Item | URL | Status |",
        "| --- | --- | --- |",
    ]
    for label, url, status, _kind in broken:
        lines.append(f"| {label} | {url} | {format_status(status)} |")
    lines.append("")
    lines.append("This issue is updated in place by the `planting-links` workflow.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check planting source and seed URLs.")
    parser.add_argument("path", nargs="?", default=str(DEFAULT_PATH), help="path to plants.json")
    parser.add_argument("--report", metavar="FILE", help="write a markdown report of broken links")
    args = parser.parse_args()
    path = Path(args.path)
    items = collect(path)
    results = check_all(items)
    broken = [row for row in results if row[3] == "broken"]

    width = max(len(label) for label, *_ in results)
    for label, url, status, kind in results:
        mark = "BROKEN" if kind == "broken" else "ok"
        print(f"{mark:<7} {label:<{width}}  {format_status(status):<24}  {url}")

    print()
    print(f"checked {len(results)} URLs, {len(broken)} broken")
    if args.report:
        report = Path(args.report)
        if broken:
            report.write_text(render_markdown(results), encoding="utf-8")
        else:
            report.write_text("All planting source and seed URLs passed the link check.\n", encoding="utf-8")
        print(f"wrote {report}")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
