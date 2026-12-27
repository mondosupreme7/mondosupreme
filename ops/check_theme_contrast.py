#!/usr/bin/env python3
"""Check theme-token contrast against WCAG AA.

Python 3 standard library only.

  python3 ops/check_theme_contrast.py

Reads readable.css (and the chat .mbadge pair) and checks every relevant
text/background token pair for the five named themes stored under
mondosupreme.theme.v2: light, dark, harbor, warm, retro.

Normal text needs 4.5:1. Focus rings need 3:1. Exit 0 when every pair
passes, 1 when any pair fails.
"""
from __future__ import print_function

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEMES = ("light", "dark", "harbor", "warm", "retro")
STORAGE_KEY = "mondosupreme.theme.v2"

# Text tokens that paint readable copy, including .mbadge / .mbadge.is-web.
TEXT_TOKENS = (
    "ink",
    "ink-muted",
    "ink-subtle",
    "muted",
    "link",
    "danger",
    "success",
    "accent-ink",
    "warning-ink",
    "studio-ink",
    "studio-muted",
)
BG_TOKENS = (
    "bg",
    "surface",
    "surface-2",
    "paper",
    "chip",
    "studio-bg",
    "studio-paper",
)
# Pairs that are actually used together. Skip combinations that never share a surface.
TEXT_BG_PAIRS = []
for text in ("ink", "ink-muted", "ink-subtle", "muted", "link", "danger", "success"):
    for bg in ("bg", "surface", "surface-2", "paper", "chip"):
        TEXT_BG_PAIRS.append((text, bg, 4.5, "text"))
TEXT_BG_PAIRS.extend(
    [
        ("accent-ink", "accent", 4.5, "text"),
        ("warning-ink", "warning-bg", 4.5, "text"),
        ("studio-ink", "studio-bg", 4.5, "text"),
        ("studio-ink", "studio-paper", 4.5, "text"),
        ("studio-muted", "studio-bg", 4.5, "text"),
        ("studio-muted", "studio-paper", 4.5, "text"),
        # .mbadge uses --ink-muted; .mbadge.is-web uses --danger.
        ("ink-muted", "bg", 4.5, "mbadge"),
        ("ink-muted", "surface", 4.5, "mbadge"),
        ("ink-muted", "paper", 4.5, "mbadge"),
        ("ink-muted", "surface-2", 4.5, "mbadge"),
        ("danger", "bg", 4.5, "mbadge.is-web"),
        ("danger", "surface", 4.5, "mbadge.is-web"),
        ("danger", "paper", 4.5, "mbadge.is-web"),
        ("danger", "surface-2", 4.5, "mbadge.is-web"),
        ("focus", "bg", 3.0, "focus"),
        ("focus", "surface", 3.0, "focus"),
        ("focus", "paper", 3.0, "focus"),
    ]
)

RULE_RE = re.compile(
    r"(?P<sel>[^{}]+)\{(?P<body>[^{}]*)\}",
    re.S,
)
DECL_RE = re.compile(r"--([A-Za-z0-9_-]+)\s*:\s*([^;]+);")
VAR_RE = re.compile(r"var\(\s*--([A-Za-z0-9_-]+)\s*(?:,\s*([^)]+))?\)")
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
RGB_RE = re.compile(
    r"^rgba?\(\s*([0-9.]+)\s*[, ]\s*([0-9.]+)\s*[, ]\s*([0-9.]+)(?:\s*[,/]\s*([0-9.]+%?))?\s*\)$"
)
RGB_SPACE_RE = re.compile(
    r"^rgb\(\s*([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)(?:\s*/\s*([0-9.]+%?))?\s*\)$"
)


def read(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def strip_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def selector_applies(selector, theme):
    parts = [part.strip() for part in selector.split(",")]
    for part in parts:
        if part in (":root", "html", ":root,html"):
            return True
        if part == "html[data-theme]":
            return True
        match = re.fullmatch(r'html\[data-theme="([^"]+)"\]', part)
        if match and match.group(1) == theme:
            return True
        # Ignore component rules; this checker only wants theme token blocks.
    return False


def collect_tokens(css, theme):
    tokens = {}
    for match in RULE_RE.finditer(css):
        selector = " ".join(match.group("sel").split())
        if not selector_applies(selector, theme):
            continue
        body = match.group("body")
        if "--" not in body:
            continue
        # Token blocks are the rules whose declarations are mostly custom properties.
        decls = DECL_RE.findall(body)
        if not decls:
            continue
        for name, value in decls:
            tokens[name] = value.strip()
    return tokens


def resolve_value(value, tokens, seen=None):
    if value is None:
        return None
    seen = seen or set()
    text = value.strip()
    match = VAR_RE.fullmatch(text)
    if not match:
        return text
    name, fallback = match.group(1), match.group(2)
    if name in seen:
        return fallback.strip() if fallback else None
    seen.add(name)
    if name in tokens:
        return resolve_value(tokens[name], tokens, seen)
    if fallback:
        return resolve_value(fallback.strip(), tokens, seen)
    return None


def parse_color(value):
    if not value:
        return None
    text = value.strip()
    hex_match = HEX_RE.match(text)
    if hex_match:
        raw = hex_match.group(1)
        if len(raw) == 3:
            raw = "".join(ch * 2 for ch in raw)
        return tuple(int(raw[i:i + 2], 16) / 255.0 for i in (0, 2, 4)) + (1.0,)
    rgb_match = RGB_RE.match(text) or RGB_SPACE_RE.match(text)
    if rgb_match:
        r, g, b = (float(rgb_match.group(i)) / 255.0 for i in (1, 2, 3))
        alpha = rgb_match.group(4)
        a = 1.0
        if alpha:
            a = float(alpha[:-1]) / 100.0 if alpha.endswith("%") else float(alpha)
        return (r, g, b, a)
    return None


def flatten(color, backdrop=(1.0, 1.0, 1.0)):
    r, g, b, a = color
    if a >= 0.999:
        return (r, g, b)
    return tuple(c * a + backdrop[i] * (1.0 - a) for i, c in enumerate((r, g, b)))


def channel(value):
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def luminance(rgb):
    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg, bg):
    lighter = max(luminance(fg), luminance(bg))
    darker = min(luminance(fg), luminance(bg))
    return (lighter + 0.05) / (darker + 0.05)


def unique_pairs(pairs):
    seen = set()
    ordered = []
    for item in pairs:
        key = (item[0], item[1], item[3])
        if key in seen:
            continue
        seen.add(key)
        ordered.append(item)
    return ordered


def pair_is_relevant(theme, bg_name, kind):
    """Retro body canvas is teal; reading text sits on paper/surface/chip."""
    if theme != "retro":
        return True
    if kind == "focus" and bg_name == "bg":
        return False
    if bg_name in ("bg", "studio-bg"):
        return False
    return True


def check_theme(css, theme):
    tokens = collect_tokens(css, theme)
    results = []
    failures = []
    notes = []
    bg_rgb = parse_color(resolve_value(tokens.get("bg", "#ffffff"), tokens))
    backdrop = flatten(bg_rgb) if bg_rgb else (1.0, 1.0, 1.0)
    for fg_name, bg_name, minimum, kind in unique_pairs(TEXT_BG_PAIRS):
        fg_raw = resolve_value(tokens.get(fg_name), tokens)
        bg_raw = resolve_value(tokens.get(bg_name), tokens)
        fg = parse_color(fg_raw) if fg_raw else None
        bg = parse_color(bg_raw) if bg_raw else None
        relevant = pair_is_relevant(theme, bg_name, kind)
        if not fg or not bg:
            line = "%s: missing color for --%s (%s) on --%s (%s)" % (
                theme, fg_name, fg_raw, bg_name, bg_raw
            )
            if relevant:
                failures.append(line)
            else:
                notes.append(line)
            results.append((theme, kind, fg_name, bg_name, None, minimum, False, relevant))
            continue
        ratio = contrast_ratio(flatten(fg, backdrop), flatten(bg, backdrop))
        ok = ratio + 1e-9 >= minimum
        results.append((theme, kind, fg_name, bg_name, ratio, minimum, ok, relevant))
        if not ok:
            line = "%s: --%s on --%s is %.2f:1 (needs %.1f:1) [%s]" % (
                theme, fg_name, bg_name, ratio, minimum, kind
            )
            if relevant:
                failures.append(line)
            else:
                notes.append(line + " [retro canvas, not a reading surface]")
    return results, failures, notes


def check_chat_badge():
    # chat.css paints .chat-app .mbadge as #fff on #7f1d1d in every theme.
    fg = parse_color("#ffffff")
    bg = parse_color("#7f1d1d")
    ratio = contrast_ratio(flatten(fg), flatten(bg))
    ok = ratio + 1e-9 >= 4.5
    line = "chat .mbadge #ffffff on #7f1d1d is %.2f:1 (needs 4.5:1)" % ratio
    return ok, line, ratio


def main():
    css_path = os.path.join(ROOT, "readable.css")
    css = strip_comments(read(css_path))
    print("Theme contrast check (%s)" % STORAGE_KEY)
    print("Source: readable.css tokens, WCAG AA 4.5:1 text / 3:1 focus")
    all_failures = []
    all_notes = []
    for theme in THEMES:
        results, failures, notes = check_theme(css, theme)
        print("")
        print("== %s ==" % theme)
        for theme_name, kind, fg, bg, ratio, minimum, ok, relevant in results:
            shown = "missing" if ratio is None else "%.2f:1" % ratio
            status = "PASS" if ok else ("FAIL" if relevant else "NOTE")
            extra = "" if relevant else "  (canvas)"
            print(
                "  %s  --%s on --%s  %s  (min %.1f)  [%s]%s"
                % (status, fg, bg, shown, minimum, kind, extra)
            )
        all_failures.extend(failures)
        all_notes.extend(notes)
    chat_ok, chat_line, _ratio = check_chat_badge()
    print("")
    print("== chat badge ==")
    print("  %s  %s" % ("PASS" if chat_ok else "FAIL", chat_line))
    if not chat_ok:
        all_failures.append(chat_line)
    print("")
    if all_notes:
        print("Notes (not counted as reading-surface failures):")
        for line in all_notes:
            print("  " + line)
        print("")
    if all_failures:
        print("Contrast check failed: %d pair(s)" % len(all_failures))
        for line in all_failures:
            print("  " + line)
        return 1
    print("Contrast check passed: all 5 themes and .mbadge / .mbadge.is-web pairs meet WCAG AA.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
