#!/usr/bin/env python3
"""Monthly check of the seed purchase links on the planting page.

Reads crops[].seed.url in planting/plants.json and writes
ops/state/planting-links.json, a small public file. Gardener only needs to look
when brokenCount is above 0.

Each unique URL gets a HEAD request, then a GET (the GET also reads the page so
out-of-stock text can be seen). Results:
  broken      404, 410, DNS failure, or a redirect to the site's homepage or a
              search page
  outOfStock  the page says "out of stock", "sold out" or "currently unavailable"
              in its visible text, or its structured data says OutOfStock
  unverified  403, 429, a timeout, a connection error, or any other status, since
              seed shops often block bots
  ok          anything else

checkedAt is kept from the previous file when nothing else changed, so a rerun
with the same result does not commit. Standard library only. No keys, no secrets.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLANTS = ROOT / "planting" / "plants.json"
STATE = ROOT / "ops" / "state" / "planting-links.json"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
TIMEOUT_SECONDS = 20
PAUSE_SECONDS = 1.0
MAX_BODY_BYTES = 3_000_000
BROKEN_CODES = {404, 410}
SCHEMA_OUT = re.compile(r"schema\.org/(OutOfStock|SoldOut)\b", re.I)
OUT_TEXT = re.compile(r"\b(out of stock|sold out|currently unavailable)\b", re.I)
BACK_IN = re.compile(r"\b(back|notify)[^.!?]{0,60}$", re.I)


def collect(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for crop in data.get("crops") or []:
        seed = crop.get("seed") if isinstance(crop, dict) else None
        if not isinstance(seed, dict):
            continue
        url = seed.get("url")
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            row = {"plant": crop.get("name") or "unknown crop", "url": url}
            if seed.get("variety"):
                row["variety"] = seed["variety"]
            rows.append(row)
    return rows


def _request(url: str, method: str):
    """Return (status, final_url, body_text). status is an int or a string."""
    req = urllib.request.Request(
        url,
        method=method,
        headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            body = ""
            if method == "GET":
                raw = resp.read(MAX_BODY_BYTES)
                charset = resp.headers.get_content_charset() or "utf-8"
                body = raw.decode(charset, "replace")
            return int(resp.status), resp.geturl(), body
    except urllib.error.HTTPError as exc:
        body = ""
        if method == "GET":
            try:
                body = exc.read(MAX_BODY_BYTES).decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                body = ""
        return int(exc.code), exc.geturl() or url, body
    except (socket.timeout, TimeoutError):
        return "timeout", url, ""
    except socket.gaierror as exc:
        return f"DNS failure ({exc})", url, ""
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, (socket.timeout, TimeoutError)):
            return "timeout", url, ""
        if isinstance(reason, socket.gaierror):
            return f"DNS failure ({reason})", url, ""
        text = str(reason).lower()
        if "timed out" in text or "timeout" in text:
            return "timeout", url, ""
        if any(n in text for n in ("name or service not known", "nodename nor servname",
                                   "temporary failure in name resolution", "getaddrinfo",
                                   "name resolution")):
            return f"DNS failure ({reason})", url, ""
        return f"error: {reason}", url, ""
    except Exception as exc:  # noqa: BLE001
        return f"error: {exc}", url, ""


def redirected_away(url: str, final: str) -> str | None:
    """Reason when the final URL is the site's homepage or a search page."""
    a = urllib.parse.urlsplit(url)
    b = urllib.parse.urlsplit(final)
    if (a.path.rstrip("/") == "" ) and not a.query:
        return None  # the link itself is a homepage
    if final.rstrip("/") == url.rstrip("/"):
        return None
    path = b.path.rstrip("/").lower()
    query = urllib.parse.parse_qs(b.query)
    if path == "":
        return "redirected to the homepage"
    if "search" in path.split("/") or ({"q", "s", "query", "keyword"} & set(query) and "product" not in path):
        return "redirected to a search page"
    return None


def visible_text(body: str) -> str:
    body = re.sub(r"(?is)<(script|style|noscript|template)\b.*?</\1>", " ", body)
    body = re.sub(r"(?s)<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", html.unescape(body))


def out_of_stock(body: str) -> str | None:
    m = SCHEMA_OUT.search(body)
    if m:
        return f"structured data says {m.group(1)}"
    text = visible_text(body)
    for m in OUT_TEXT.finditer(text):
        before = text[max(0, m.start() - 70):m.start()]
        if BACK_IN.search(before):
            continue  # "notify me when back in stock" style text
        return f'page says "{m.group(1).lower()}"'
    return None


def check(url: str) -> dict:
    head_status, _, _ = _request(url, "HEAD")
    status, final, body = _request(url, "GET")
    if isinstance(status, str) and status.startswith("DNS failure") or status in BROKEN_CODES:
        reason = status if isinstance(status, str) else f"HTTP {status}"
        if isinstance(head_status, int) and head_status in BROKEN_CODES and status != head_status:
            reason = f"HTTP {status} (HEAD {head_status})"
        return {"kind": "broken", "status": status, "reason": reason}
    if isinstance(status, str) and isinstance(head_status, str) and head_status.startswith("DNS failure"):
        return {"kind": "broken", "status": status, "reason": head_status}
    if isinstance(status, int) and 200 <= status < 300:
        away = redirected_away(url, final)
        if away:
            return {"kind": "broken", "status": status, "reason": f"{away} ({final})"}
        oos = out_of_stock(body)
        if oos:
            return {"kind": "outOfStock", "status": status, "reason": oos}
        return {"kind": "ok", "status": status, "reason": ""}
    return {"kind": "unverified", "status": status, "reason": ""}


def build(rows: list[dict], checker=check, pause: float = PAUSE_SECONDS) -> dict:
    cache: dict[str, dict] = {}
    broken, unverified = [], []
    for row in rows:
        url = row["url"]
        if url not in cache:
            if cache and pause:
                time.sleep(pause)
            cache[url] = checker(url)
        res = cache[url]
        if res["kind"] in ("broken", "outOfStock"):
            item = {"plant": row["plant"]}
            if "variety" in row:
                item["variety"] = row["variety"]
            item.update({"url": url, "status": res["status"], "reason": res["reason"]})
            if res["kind"] == "outOfStock":
                item["reason"] = "out of stock: " + res["reason"]
            broken.append(item)
        elif res["kind"] == "unverified":
            unverified.append({"plant": row["plant"], "url": url, "status": res["status"]})
    return {
        "schemaVersion": 1,
        "checkedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "total": len(rows),
        "brokenCount": len(broken),
        "broken": broken,
        "unverified": unverified,
    }


def keep_checked_at(new: dict, old: dict | None) -> dict:
    if isinstance(old, dict) and old.get("checkedAt"):
        a = {k: v for k, v in new.items() if k != "checkedAt"}
        b = {k: v for k, v in old.items() if k != "checkedAt"}
        if a == b:
            new["checkedAt"] = old["checkedAt"]
    return new


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plants", default=str(PLANTS))
    parser.add_argument("--out", default=str(STATE))
    args = parser.parse_args(argv)
    rows = collect(Path(args.plants))
    state = build(rows)
    out = Path(args.out)
    old = None
    if out.exists():
        try:
            old = json.loads(out.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            old = None
    state = keep_checked_at(state, old)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checked {state['total']} seed links ({len({r['url'] for r in rows})} unique), "
          f"{state['brokenCount']} broken or out of stock, {len(state['unverified'])} unverified")
    for b in state["broken"]:
        print(f"  BROKEN     {b['plant']}  {b['status']}  {b['reason']}  {b['url']}")
    for u in state["unverified"]:
        print(f"  unverified {u['plant']}  {u['status']}  {u['url']}")
    print(f"wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
