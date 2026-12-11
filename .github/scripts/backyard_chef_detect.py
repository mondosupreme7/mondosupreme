#!/usr/bin/env python3
"""List Backyard Chef uploads that are not in the recipes index yet.

Writes ops/state/backyard-chef-pending.json, a small public file. A routine reads
it and writes recipes only when it changes. Writing a recipe needs judgment; this
only finds the videos. Standard library only. No keys, no secrets.

Source: the channel's public RSS feed. When that answers 404 or 500 (it does for
hours at a time) the script reads the same channel's public /videos page. When
neither works it leaves the file as it was and exits 0 with a warning.
"""
import html
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CHANNEL_ID = "UCnnpsKRy_EpMU7s-GRHOdYg"
CHANNEL_URL = "https://www.youtube.com/@BackyardChef"
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
INDEX = os.path.join(ROOT, "recipes", "collections", "backyard-chef-index.json")
STATE = os.path.join(ROOT, "ops", "state", "backyard-chef-pending.json")
IGNORE = os.path.join(ROOT, "ops", "state", "backyard-chef-ignore.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def fetch(url, tries=3):
    last = None
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001 - retry any network error
            last = exc
            time.sleep(2 * (n + 1))
    sys.stderr.write(f"fetch failed: {type(last).__name__}\n")
    return None


def parse_feed(text):
    """[{id, title, publishedAt}] newest first, from the Atom feed text."""
    rows = []
    root = ET.fromstring(text)
    for entry in root.findall("a:entry", NS):
        vid = (entry.findtext("yt:videoId", default="", namespaces=NS) or "").strip()
        title = (entry.findtext("a:title", default="", namespaces=NS) or "").strip()
        published = (entry.findtext("a:published", default="", namespaces=NS) or "").strip()
        if VIDEO_ID.match(vid):
            rows.append({"id": vid, "title": html.unescape(title), "publishedAt": published or None})
    rows.sort(key=lambda r: r["publishedAt"] or "", reverse=True)
    return rows


def _unjson(raw):
    try:
        return json.loads('"' + raw + '"')
    except ValueError:
        return raw


def parse_page(text):
    """[{id, title, publishedAt}] from the public /videos page (no dates there).

    Handles the current lockupViewModel markup and the older videoRenderer markup.
    """
    rows, seen = [], set()
    title_re = re.compile(r'"lockupMetadataViewModel":\{"title":\{"content":"((?:[^"\\]|\\.)*)"')
    titles = [(m.start(), m.group(1)) for m in title_re.finditer(text)]
    id_re = re.compile(r'"contentId":"([A-Za-z0-9_-]{11})","contentType":"LOCKUP_CONTENT_TYPE_VIDEO"')
    for m in id_re.finditer(text):
        vid = m.group(1)
        before = [t for pos, t in titles if m.start() - 12000 < pos < m.start()]
        if vid in seen or not before:
            continue
        seen.add(vid)
        rows.append({"id": vid, "title": _unjson(before[-1]), "publishedAt": None})
    old_re = re.compile(
        r'"videoRenderer":\{"videoId":"([A-Za-z0-9_-]{11})".{0,4000}?"title":\{"runs":\[\{"text":"((?:[^"\\]|\\.)*)"'
    )
    for vid, raw in old_re.findall(text):
        if vid not in seen:
            seen.add(vid)
            rows.append({"id": vid, "title": _unjson(raw), "publishedAt": None})
    return rows


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def indexed_ids(index):
    return {row[3] for row in (index or {}).get("items", []) if len(row) > 3 and row[3]}


def pending(videos, known, ignored):
    out = []
    for v in videos:
        if v["id"] in known or v["id"] in ignored:
            continue
        out.append({
            "id": v["id"],
            "title": v["title"],
            "publishedAt": v["publishedAt"],
            "url": f"https://www.youtube.com/watch?v={v['id']}",
        })
    return out


def build_state(rows):
    return {
        "schemaVersion": 1,
        "channelId": CHANNEL_ID,
        "channelUrl": CHANNEL_URL,
        "latestId": rows[0]["id"] if rows else None,
        "pendingCount": len(rows),
        "pending": rows,
    }


def render(state):
    return json.dumps(state, indent=2, ensure_ascii=False) + "\n"


def main():
    index = load_json(INDEX, None)
    known = indexed_ids(index)
    if len(known) < 100:
        print("::warning::recipes index looks empty; leaving the pending file alone")
        return 0
    ignored = set((load_json(IGNORE, {}) or {}).get("ids", []))

    videos = []
    text = fetch(FEED)
    if text:
        try:
            videos = parse_feed(text)
        except ET.ParseError:
            videos = []
    if not videos:
        text = fetch(CHANNEL_URL + "/videos")
        if text:
            videos = parse_page(text)
    if not videos:
        print("::warning::could not read the Backyard Chef feed or channel page; file left as it was")
        return 0

    new = render(build_state(pending(videos, known, ignored)))
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    try:
        with open(STATE, encoding="utf-8") as fh:
            old = fh.read()
    except OSError:
        old = None
    if old == new:
        print("Pending list unchanged.")
        return 0
    with open(STATE, "w", encoding="utf-8") as fh:
        fh.write(new)
    print("Pending list updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
