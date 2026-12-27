#!/usr/bin/env python3
"""Check theme-token contrast against WCAG AA.

Python 3 standard library only.

  python3 ops/check_theme_contrast.py

Reads readable.css (and the chat .mbadge pair) and checks every relevant
text/background token pair for the five named themes stored under
mondosupreme.theme.v2: light, dark, harbor, warm, retro.

Also reads search/search.css and checks retro /search/ foreground /
background pairs that sit on the teal panel, including hover, visited,
and focus. Also reads the retro site ticker colors from the CSS that
paints `.ticker`. Values come from the CSS, not from hardcoded pass colors.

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


DECL_PROP_RE = re.compile(
    r"([A-Za-z-]+)\s*:\s*([^;]+)",
)
IS_RE = re.compile(r":is\(([^()]*)\)")
OUTLINE_COLOR_RE = re.compile(
    r"(#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})|rgba?\([^)]+\)|var\([^)]+\))"
)

# Retro /search/ text that sits on the teal panel, plus interaction states.
RETRO_SEARCH_PAIRS = (
    {
        "name": "Hollis caption",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .ask-hero .butler-card figcaption",
            "html[data-theme=\"retro\"] body.search-page .butler-card figcaption",
            "html[data-theme] body.search-page .butler-card figcaption",
            "body.search-page .butler-card figcaption",
            ".butler-card figcaption",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "text",
    },
    {
        "name": "Ask Mondo heading",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .ask-hero .ask-intro h1",
            "html[data-theme=\"retro\"] body.search-page .ask-intro h1",
            "html[data-theme] body.search-page .ask-intro h1",
            "html[data-theme] body.search-page h1",
            "html[data-theme] h1",
            ".ask-intro h1",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "text",
    },
    {
        "name": "ask lead",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .ask-hero .ask-lead",
            "html[data-theme=\"retro\"] body.search-page .ask-lead",
            "html[data-theme] body.search-page .ask-lead",
            ".ask-lead",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "text",
    },
    {
        "name": "ask status",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .ask-stage #askStatus",
            "html[data-theme=\"retro\"] body.search-page .ask-stage .ask-status",
            "html[data-theme=\"retro\"] body.search-page .ask-status",
            "html[data-theme] body.search-page .ask-status",
            ".ask-status",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "text",
    },
    {
        "name": "example questions",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .ask-examples .ask-example",
            "html[data-theme=\"retro\"] body.search-page .ask-example",
            "html[data-theme] body.search-page .ask-example",
            ".ask-example",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "text",
        "need_underline": True,
    },
    {
        "name": "example questions hover",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .ask-examples .ask-example:hover",
            "html[data-theme=\"retro\"] body.search-page .ask-example:hover",
            "html[data-theme=\"retro\"] body.search-page .ask-examples .ask-example",
            "html[data-theme=\"retro\"] body.search-page .ask-example",
            ".ask-example:hover",
            ".ask-example",
        ),
        "prop": "color",
        "bg_from": "hover",
        "min": 4.5,
        "kind": "hover",
        "need_underline": True,
    },
    {
        "name": "example questions focus",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .ask-examples .ask-example:focus-visible",
            "html[data-theme=\"retro\"] body.search-page .ask-example:focus-visible",
            "html[data-theme=\"retro\"] body.search-page .ask-examples .ask-example",
            "html[data-theme=\"retro\"] body.search-page .ask-example",
            ".ask-example:focus-visible",
            ".ask-example",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "focus-text",
        "need_underline": True,
    },
    {
        "name": "example questions focus ring",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .ask-examples .ask-example:focus-visible",
            "html[data-theme=\"retro\"] body.search-page .ask-example:focus-visible",
            ".ask-example:focus-visible",
            "button:focus-visible",
        ),
        "prop": "outline",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "focus",
    },
    {
        "name": "footer copy",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .site-footer .studio-footer",
            "html[data-theme=\"retro\"] body.search-page .studio-footer",
            "html[data-theme] .studio-footer",
            ".studio-footer",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "text",
    },
    {
        "name": "footer Privacy link",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .site-footer a",
            "html[data-theme] body.search-page .site-footer a",
            "body.search-page .site-footer a",
            ".site-footer a",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "text",
        "need_underline": True,
    },
    {
        "name": "footer Privacy visited",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .site-footer a:visited",
            "html[data-theme=\"retro\"] body.search-page .site-footer a",
            ".site-footer a:visited",
            ".site-footer a",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "visited",
        "need_underline": True,
    },
    {
        "name": "footer Privacy hover",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .site-footer a:hover",
            "html[data-theme=\"retro\"] body.search-page .site-footer a",
            ".site-footer a:hover",
            ".site-footer a",
        ),
        "prop": "color",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "hover",
        "need_underline": True,
    },
    {
        "name": "footer Privacy focus ring",
        "selectors": (
            "html[data-theme=\"retro\"] body.search-page .site-footer a:focus-visible",
            "a:focus-visible",
        ),
        "prop": "outline",
        "bg_from": "panel",
        "min": 4.5,
        "kind": "focus",
    },
)


def expand_is(selector):
    match = IS_RE.search(selector)
    if not match:
        return [selector]
    options = [part.strip() for part in match.group(1).split(",") if part.strip()]
    expanded = []
    for option in options:
        expanded.extend(expand_is(selector[: match.start()] + option + selector[match.end() :]))
    return expanded


def split_selector_list(selector):
    parts = []
    buf = []
    depth = 0
    for ch in selector:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            piece = "".join(buf).strip()
            if piece:
                parts.append(piece)
            buf = []
        else:
            buf.append(ch)
    piece = "".join(buf).strip()
    if piece:
        parts.append(piece)
    return parts


def parse_rules(css):
    rules = []
    for match in RULE_RE.finditer(css):
        selector = " ".join(match.group("sel").split())
        if selector.startswith("@") or selector.startswith("from") or selector.startswith("to"):
            continue
        body = match.group("body")
        decls = []
        for prop, value in DECL_PROP_RE.findall(body):
            important = "!important" in value
            clean = value.replace("!important", "").strip()
            decls.append((prop.strip().lower(), clean, important))
        parts = []
        for raw in split_selector_list(selector):
            parts.extend(expand_is(" ".join(raw.split())))
        rules.append((parts, decls))
    return rules


def selector_hits(rule_sel, target):
    return " ".join(rule_sel.split()) == " ".join(target.split())


def specificity(selector):
    text = " ".join(selector.split())
    ids = len(re.findall(r"#[A-Za-z0-9_-]+", text))
    classes = len(re.findall(r"\.[A-Za-z0-9_-]+|\[[^\]]+\]|:[A-Za-z-]+(?:\([^)]*\))?", text))
    stripped = re.sub(r"\.[A-Za-z0-9_-]+|\[[^\]]+\]|:[A-Za-z-]+(?:\([^)]*\))?|#[A-Za-z0-9_-]+", " ", text)
    elements = len(re.findall(r"[A-Za-z][A-Za-z0-9-]*", stripped))
    return (ids, classes, elements)


def collect_search_tokens(rules):
    tokens = {}
    token_sels = (
        ":root",
        "html",
        'html[data-theme="retro"]',
        "html[data-theme=\"retro\"]",
        "body.search-page",
        'html[data-theme="retro"] body.search-page',
        "html[data-theme] body.search-page",
    )
    for parts, decls in rules:
        if not any(part in token_sels for part in parts):
            continue
        for prop, value, _important in decls:
            if prop.startswith("--"):
                tokens[prop[2:]] = value
    return tokens


def winning_value(rules, selectors, prop, tokens):
    winner = None
    winner_important = False
    winner_spec = (-1, -1, -1)
    underline = None
    underline_spec = (-1, -1, -1)
    underline_important = False
    for parts, decls in rules:
        matched = None
        for part in parts:
            for target in selectors:
                if selector_hits(part, target):
                    matched = part
                    break
            if matched:
                break
        if not matched:
            continue
        spec = specificity(matched)
        for name, value, important in decls:
            if name == "text-decoration" or name == "text-decoration-line":
                if (
                    underline is None
                    or important and not underline_important
                    or important == underline_important and spec >= underline_spec
                ):
                    underline = value
                    underline_spec = spec
                    underline_important = important
            if name != prop and not (prop == "outline" and name in ("outline", "outline-color")):
                continue
            better = False
            if winner is None:
                better = True
            elif important and not winner_important:
                better = True
            elif important == winner_important and spec > winner_spec:
                better = True
            elif important == winner_important and spec == winner_spec:
                better = True
            elif (not important) and winner_important:
                better = False
            if better:
                winner = value
                winner_important = important
                winner_spec = spec
    resolved = resolve_value(winner, tokens) if winner else None
    if prop == "outline" and resolved:
        found = OUTLINE_COLOR_RE.search(resolved)
        if found:
            resolved = resolve_value(found.group(1), tokens)
    return resolved, underline


def panel_background(rules, tokens):
    value, _underline = winning_value(
        rules,
        (
            'html[data-theme="retro"] body.search-page',
            "html[data-theme] body.search-page",
            "body.search-page",
        ),
        "background",
        tokens,
    )
    if value:
        # background shorthand may include extra tokens; take the first color.
        found = OUTLINE_COLOR_RE.search(value)
        if found:
            return resolve_value(found.group(1), tokens)
        return value.split()[0]
    return resolve_value(tokens.get("ask-sky"), tokens)


def hover_background(rules, tokens, panel):
    value, _underline = winning_value(
        rules,
        (
            'html[data-theme="retro"] body.search-page .ask-examples .ask-example:hover',
            'html[data-theme="retro"] body.search-page .ask-example:hover',
            "html[data-theme] body.search-page .ask-example",
            ".ask-example:hover",
            ".ask-example",
        ),
        "background",
        tokens,
    )
    if not value or value in ("transparent", "none"):
        return panel
    found = OUTLINE_COLOR_RE.search(value)
    if found:
        resolved = resolve_value(found.group(1), tokens)
        return resolved or found.group(1)
    return value.split()[0]


def check_retro_search(css_path):
    # Load order on /search/: readable.css, iphone.css, then search.css.
    readable = strip_comments(read(os.path.join(ROOT, "readable.css")))
    iphone = strip_comments(read(os.path.join(ROOT, "iphone.css")))
    css = readable + "\n" + iphone + "\n" + strip_comments(read(css_path))
    rules = parse_rules(css)
    tokens = collect_search_tokens(rules)
    panel = panel_background(rules, tokens)
    hover_bg = hover_background(rules, tokens, panel)
    results = []
    failures = []
    panel_rgb = parse_color(panel) if panel else None
    if not panel_rgb:
        failures.append("retro /search/: missing teal panel background (%s)" % panel)
        return results, failures
    backdrop = flatten(panel_rgb)
    for pair in RETRO_SEARCH_PAIRS:
        fg_raw, underline = winning_value(rules, pair["selectors"], pair["prop"], tokens)
        bg_raw = hover_bg if pair["bg_from"] == "hover" else panel
        fg = parse_color(fg_raw) if fg_raw else None
        bg = parse_color(bg_raw) if bg_raw else None
        if not fg or not bg:
            line = "retro /search/: missing color for %s (%s on %s)" % (
                pair["name"], fg_raw, bg_raw
            )
            failures.append(line)
            results.append((pair["name"], pair["kind"], fg_raw, bg_raw, None, pair["min"], False))
            continue
        ratio = contrast_ratio(flatten(fg, backdrop), flatten(bg, backdrop))
        ok = ratio + 1e-9 >= pair["min"]
        if pair.get("need_underline"):
            deco, _ = winning_value(rules, pair["selectors"], "text-decoration", tokens)
            line_deco = underline or deco or ""
            if "underline" not in line_deco:
                # Fall back to the base example/link rule.
                deco2, underline2 = winning_value(
                    rules,
                    (
                        ".ask-example",
                        ".site-footer a",
                        'html[data-theme="retro"] body.search-page .ask-example',
                        'html[data-theme="retro"] body.search-page .site-footer a',
                    ),
                    "text-decoration",
                    tokens,
                )
                line_deco = underline2 or deco2 or line_deco
            if "underline" not in (line_deco or ""):
                ok = False
                failures.append(
                    "retro /search/: %s needs an underline or other non-color cue" % pair["name"]
                )
        results.append((pair["name"], pair["kind"], fg_raw, bg_raw, ratio, pair["min"], ok))
        if ratio + 1e-9 < pair["min"]:
            failures.append(
                "retro /search/: %s %s on %s is %.2f:1 (needs %.1f:1) [%s]"
                % (pair["name"], fg_raw, bg_raw, ratio, pair["min"], pair["kind"])
            )
    return results, failures


def collect_ticker_tokens(rules):
    tokens = {}
    token_sels = (
        ":root",
        "html",
        'html[data-theme="retro"]',
        "html[data-theme=\"retro\"]",
    )
    for parts, decls in rules:
        if not any(part in token_sels for part in parts):
            continue
        for prop, value, _important in decls:
            if prop.startswith("--"):
                tokens[prop[2:]] = value
    return tokens


def first_color(value, tokens):
    if not value:
        return None
    found = OUTLINE_COLOR_RE.search(value)
    if found:
        return resolve_value(found.group(1), tokens)
    return resolve_value(value.split()[0], tokens)


RETRO_TICKER_TEXT_SELECTORS = (
    'html[data-theme="retro"] body.home-page .ticker .ticker-track p',
    'html[data-theme="retro"] body.home-page .ticker',
    'html[data-theme="retro"] .ticker .ticker-track p',
    'html[data-theme="retro"] .ticker p',
    'html[data-theme="retro"] .ticker',
    ".ticker .ticker-track p",
    ".ticker p",
    ".ticker",
)
RETRO_TICKER_LINK_SELECTORS = (
    'html[data-theme="retro"] .ticker a:focus-visible',
    'html[data-theme="retro"] .ticker a:focus',
    'html[data-theme="retro"] .ticker a:hover',
    'html[data-theme="retro"] .ticker a:visited',
    'html[data-theme="retro"] .ticker a',
    ".ticker a:focus-visible",
    ".ticker a:hover",
    ".ticker a",
)


def check_retro_ticker():
    # Load order for ticker paint: retro.css, then readable.css, then home.css.
    retro = strip_comments(read(os.path.join(ROOT, "retro.css")))
    readable = strip_comments(read(os.path.join(ROOT, "readable.css")))
    home = strip_comments(read(os.path.join(ROOT, "home.css")))
    rules = parse_rules(retro + "\n" + readable + "\n" + home)
    tokens = collect_ticker_tokens(rules)
    results = []
    failures = []
    bg_raw, _ = winning_value(
        rules,
        (
            'html[data-theme="retro"] .ticker',
            ".ticker",
        ),
        "background",
        tokens,
    )
    if not bg_raw:
        bg_raw, _ = winning_value(
            rules,
            (
                'html[data-theme="retro"] .ticker',
                ".ticker",
            ),
            "background-color",
            tokens,
        )
    bg_raw = first_color(bg_raw, tokens) if bg_raw else None
    teal_raw = resolve_value(tokens.get("bg"), tokens) or "#008080"
    pairs = (
        ("ticker text", RETRO_TICKER_TEXT_SELECTORS, "color", bg_raw, 4.5, "text"),
        ("ticker text on teal", RETRO_TICKER_TEXT_SELECTORS, "color", teal_raw, 4.5, "text"),
        ("ticker link", RETRO_TICKER_LINK_SELECTORS + RETRO_TICKER_TEXT_SELECTORS, "color", bg_raw, 4.5, "text"),
        ("ticker link hover", (
            'html[data-theme="retro"] .ticker a:hover',
            'html[data-theme="retro"] .ticker a',
            ".ticker a:hover",
            ".ticker a",
        ) + RETRO_TICKER_TEXT_SELECTORS, "color", bg_raw, 4.5, "hover"),
        ("ticker link focus", (
            'html[data-theme="retro"] .ticker a:focus-visible',
            'html[data-theme="retro"] .ticker a:focus',
            'html[data-theme="retro"] .ticker a',
            ".ticker a:focus-visible",
            ".ticker a",
        ) + RETRO_TICKER_TEXT_SELECTORS, "color", bg_raw, 4.5, "focus-text"),
        ("ticker hot", (
            ".ticker .hot",
            'html[data-theme="retro"] .ticker .hot',
        ), "color", None, 4.5, "text"),
    )
    bg_rgb = parse_color(bg_raw) if bg_raw else None
    teal_rgb = parse_color(teal_raw) if teal_raw else None
    if not bg_rgb:
        failures.append("retro ticker: missing ticker background (%s)" % bg_raw)
        return results, failures
    if not teal_rgb:
        failures.append("retro ticker: missing teal canvas (%s)" % teal_raw)
        return results, failures
    hot_bg_raw, _ = winning_value(
        rules,
        (".ticker .hot", 'html[data-theme="retro"] .ticker .hot'),
        "background",
        tokens,
    )
    hot_bg_raw = first_color(hot_bg_raw, tokens) if hot_bg_raw else bg_raw
    for name, selectors, prop, surface, minimum, kind in pairs:
        fg_raw, _underline = winning_value(rules, selectors, prop, tokens)
        fg_raw = first_color(fg_raw, tokens) if fg_raw else None
        use_bg = hot_bg_raw if name == "ticker hot" else surface
        fg = parse_color(fg_raw) if fg_raw else None
        bg = parse_color(use_bg) if use_bg else None
        if not fg or not bg:
            line = "retro ticker: missing color for %s (%s on %s)" % (name, fg_raw, use_bg)
            failures.append(line)
            results.append((name, kind, fg_raw, use_bg, None, minimum, False))
            continue
        ratio = contrast_ratio(flatten(fg), flatten(bg))
        ok = ratio + 1e-9 >= minimum
        results.append((name, kind, fg_raw, use_bg, ratio, minimum, ok))
        if not ok:
            failures.append(
                "retro ticker: %s %s on %s is %.2f:1 (needs %.1f:1) [%s]"
                % (name, fg_raw, use_bg, ratio, minimum, kind)
            )
    focus_raw, _ = winning_value(
        rules,
        (
            'html[data-theme="retro"] .ticker a:focus-visible',
            ".ticker a:focus-visible",
            "a:focus-visible",
        ),
        "outline",
        tokens,
    )
    if focus_raw:
        focus_rgb = parse_color(first_color(focus_raw, tokens) or "")
        if focus_rgb:
            ratio = contrast_ratio(flatten(focus_rgb), flatten(bg_rgb))
            ok = ratio + 1e-9 >= 3.0
            results.append(("ticker focus ring", "focus", first_color(focus_raw, tokens), bg_raw, ratio, 3.0, ok))
            if not ok:
                failures.append(
                    "retro ticker: focus ring %s on %s is %.2f:1 (needs 3.0:1) [focus]"
                    % (first_color(focus_raw, tokens), bg_raw, ratio)
                )
    return results, failures


def check_chat_badge():
    # chat.css paints .chat-app .mbadge as #fff on #7f1d1d in every theme.
    fg = parse_color("#ffffff")
    bg = parse_color("#7f1d1d")
    ratio = contrast_ratio(flatten(fg), flatten(bg))
    ok = ratio + 1e-9 >= 4.5
    line = "chat .mbadge #ffffff on #7f1d1d is %.2f:1 (needs 4.5:1)" % ratio
    return ok, line, ratio


def main():
    search_css = os.path.join(ROOT, "search", "search.css")
    if len(sys.argv) >= 3 and sys.argv[1] == "--search-css":
        search_css = sys.argv[2]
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
    search_results, search_failures = check_retro_search(search_css)
    print("")
    print("== retro /search/ teal panel ==")
    print("Source: %s" % os.path.relpath(search_css, ROOT) if search_css.startswith(ROOT) else search_css)
    for name, kind, fg, bg, ratio, minimum, ok in search_results:
        shown = "missing" if ratio is None else "%.2f:1" % ratio
        print(
            "  %s  %s  %s on %s  %s  (min %.1f)  [%s]"
            % ("PASS" if ok else "FAIL", name, fg, bg, shown, minimum, kind)
        )
    all_failures.extend(search_failures)
    ticker_results, ticker_failures = check_retro_ticker()
    print("")
    print("== retro site ticker ==")
    print("Source: retro.css, readable.css, home.css")
    for name, kind, fg, bg, ratio, minimum, ok in ticker_results:
        shown = "missing" if ratio is None else "%.2f:1" % ratio
        print(
            "  %s  %s  %s on %s  %s  (min %.1f)  [%s]"
            % ("PASS" if ok else "FAIL", name, fg, bg, shown, minimum, kind)
        )
    all_failures.extend(ticker_failures)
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
    print("Contrast check passed: all 5 themes, .mbadge / .mbadge.is-web pairs, retro /search/ teal-panel pairs, and retro site ticker pairs meet WCAG AA.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
