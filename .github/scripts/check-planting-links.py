#!/usr/bin/env python3
"""Check source and seed URLs in planting/plants.json.

Collects sources[].url and crops[].seed.url. 404, 410, and DNS failures
are broken. 403, 429, and timeouts are treated as OK, because seed sites
often block bots. Other errors are reported but not treated as broken.
Uses a browser user agent and follows redirects. No third-party packages.

Southern Exposure product pages return HTTP 200 with a JavaScript shell even
when the product is missing or sold out. For seed URLs matching
/products/<slug>/, this also reads the public JSON at
https://www.southernexposure.com/api/products/details/<slug>/. A 404 there is
broken. Out-of-stock and Florida shipping restrictions are unverified and do
not fail the run. SE robots.txt asks for Crawl-delay: 2, so SE requests wait
about 2 seconds. API errors, 429, 5xx, timeouts, and unexpected JSON warn and
continue.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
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
SE_DELAY_SECONDS = 2.0
SE_HOSTS = {"southernexposure.com", "www.southernexposure.com"}
SE_PRODUCT_PATH = re.compile(r"^/products/([^/]+)/?$")
SE_OPEN_POLICIES = {"allowBackorder", "unlimited"}
SE_POLICIES = SE_OPEN_POLICIES | {"requireStock"}

# Only these count as a failed check.
BROKEN_CODES = {404, 410}

_se_lock = threading.Lock()
_se_next = 0.0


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


def is_se_url(url: str) -> bool:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return host in SE_HOSTS


def se_product_slug(url: str) -> str | None:
    parts = urllib.parse.urlsplit(url)
    if (parts.hostname or "").lower() not in SE_HOSTS:
        return None
    match = SE_PRODUCT_PATH.match(parts.path)
    return match.group(1) if match else None


def wait_for_se() -> None:
    """Honor southernexposure.com Crawl-delay: 2 across worker threads."""
    global _se_next
    with _se_lock:
        now = time.monotonic()
        delay = _se_next - now
        if delay > 0:
            time.sleep(delay)
            now = time.monotonic()
        _se_next = now + SE_DELAY_SECONDS


def probe(url: str) -> str | int:
    if not url.startswith(("http://", "https://")):
        return "DNS failure (not an http(s) URL)"
    if is_se_url(url):
        wait_for_se()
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


def variant_available(variant: object) -> bool | None:
    """True if the variant can be bought. None means the JSON shape is unexpected.

    Matches the shop UI: requireStock is out of stock only when quantity <= 0.
    allowBackorder and unlimited stay purchasable even with zero or negative
    quantity. Inactive variants are not for sale.
    """
    if not isinstance(variant, dict):
        return None
    if variant.get("isActive") is False:
        return False
    policy = variant.get("inventoryPolicy")
    quantity = variant.get("quantity")
    if policy not in SE_POLICIES or not isinstance(quantity, (int, float)):
        return None
    if policy in SE_OPEN_POLICIES:
        return True
    return quantity > 0


def inspect_se_product(data: object) -> tuple[list[str], str | None]:
    """Return (unverified reasons, unexpected-shape warning)."""
    if not isinstance(data, dict):
        return [], "SE API JSON is not an object"
    variants = data.get("variants")
    product = data.get("product")
    if not isinstance(variants, list) or not variants or not isinstance(product, dict):
        return [], "SE API JSON missing variants or product"
    flags: list[bool] = []
    for variant in variants:
        available = variant_available(variant)
        if available is None:
            return [], "SE API JSON has an unexpected variant shape"
        flags.append(available)
    reasons = []
    if not any(flags):
        reasons.append("out of stock")
    restrictions = product.get("shippingRestrictions")
    if restrictions is None:
        restrictions = []
    if not isinstance(restrictions, list):
        return [], "SE API JSON has unexpected shippingRestrictions"
    if any(isinstance(item, str) and item.upper() == "FL" for item in restrictions):
        reasons.append("shipping restricted: FL")
    return reasons, None


def fetch_se_details(slug: str) -> tuple[str, object]:
    """Return ('broken', 404), ('ok', data), or ('warning', reason)."""
    url = f"https://www.southernexposure.com/api/products/details/{slug}/"
    wait_for_se()
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "User-Agent": UA,
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            status = int(getattr(resp, "status", None) or resp.getcode())
            raw = resp.read()
    except socket.timeout:
        return "warning", "SE API timeout"
    except TimeoutError:
        return "warning", "SE API timeout"
    except urllib.error.HTTPError as exc:
        if int(exc.code) == 404:
            return "broken", 404
        return "warning", f"SE API HTTP {exc.code}"
    except urllib.error.URLError as exc:
        reason = exc.reason
        text = str(reason).lower()
        if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in text or "timeout" in text:
            return "warning", "SE API timeout"
        return "warning", f"SE API error: {reason}"
    except Exception as exc:
        text = str(exc).lower()
        if "timed out" in text or "timeout" in text:
            return "warning", "SE API timeout"
        return "warning", f"SE API error: {exc}"
    if status == 404:
        return "broken", 404
    if status == 429 or status >= 500 or not (200 <= status < 300):
        return "warning", f"SE API HTTP {status}"
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "warning", "SE API JSON could not be parsed"
    return "ok", data


def check_se_url(url: str) -> tuple[str, str | int, str]:
    """Return (kind, status, note) for one SE product URL. Never raises."""
    slug = se_product_slug(url)
    if not slug:
        return "ok", "", ""
    try:
        kind, payload = fetch_se_details(slug)
    except Exception as exc:  # noqa: BLE001
        return "unverified", "warning", f"SE API error: {exc}"
    if kind == "broken":
        return "broken", payload, "SE API 404"
    if kind == "warning":
        return "unverified", "warning", str(payload)
    reasons, unexpected = inspect_se_product(payload)
    if unexpected:
        return "unverified", "warning", unexpected
    if reasons:
        return "unverified", 200, "; ".join(reasons)
    return "ok", 200, ""


def check_all(items: list[tuple[str, str]]) -> list[tuple[str, str, str | int, str, str]]:
    # Probe each unique URL once, then apply the result to every label.
    unique = list(dict.fromkeys(url for _, url in items))
    statuses: dict[str, str | int] = {}
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(probe, url): url for url in unique}
        for future in as_completed(futures):
            url = futures[future]
            statuses[url] = future.result()
    se_notes: dict[str, tuple[str, str | int, str]] = {}
    for url in unique:
        if not se_product_slug(url):
            continue
        if classify(statuses[url]) == "broken":
            continue
        se_notes[url] = check_se_url(url)
    results = []
    for label, url in items:
        status = statuses[url]
        kind = classify(status)
        note = ""
        extra = se_notes.get(url)
        if extra and kind != "broken":
            extra_kind, extra_status, extra_note = extra
            if extra_kind == "broken":
                status, kind, note = extra_status, "broken", extra_note
            elif extra_kind == "unverified":
                kind, note = "unverified", extra_note
                if extra_status == "warning":
                    status = extra_note or extra_status
        results.append((label, url, status, kind, note))
    return results


def format_status(status: str | int) -> str:
    return str(status)


def render_markdown(results: list[tuple[str, str, str | int, str, str]]) -> str:
    broken = [row for row in results if row[3] == "broken"]
    lines = [
        "The monthly planting link check found broken URLs in `planting/plants.json`.",
        "",
        "404, 410, and DNS failures are treated as broken. 403, 429, and timeouts are ignored because seed sites often block bots.",
        "",
        "| Item | URL | Status |",
        "| --- | --- | --- |",
    ]
    for label, url, status, _kind, note in broken:
        shown = note or format_status(status)
        lines.append(f"| {label} | {url} | {shown} |")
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
    unverified = [row for row in results if row[3] == "unverified"]

    width = max(len(label) for label, *_ in results)
    for label, url, status, kind, note in results:
        if kind == "broken":
            mark = "BROKEN"
        elif kind == "unverified":
            mark = "UNVERIFIED"
        else:
            mark = "ok"
        shown = note or format_status(status)
        print(f"{mark:<11} {label:<{width}}  {shown:<24}  {url}")

    print()
    print(f"checked {len(results)} URLs, {len(broken)} broken, {len(unverified)} unverified")
    if unverified:
        print("unverified:")
        for label, url, status, _kind, note in unverified:
            print(f"  {label}  {note or format_status(status)}  {url}")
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
