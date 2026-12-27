#!/usr/bin/env python3
"""Keep theme-color in sync with the .studio-nav bar.

Python 3 standard library only.

  python3 ops/check_theme_color.py

Reads theme-boot.js's color map, the winning .studio-nav background for
each named theme (light, dark, harbor, warm, retro) from shell.css and
readable.css, and every static HTML meta theme-color. Translucent nav
backgrounds are composited over that theme's page --bg, which is the
color the bar actually renders.

Fails when:
  - theme-boot.js is missing a theme or a color disagrees with the nav
  - a static HTML theme-color differs from the expected light/dark value
  - a page that loads theme-boot.js has no theme-color meta

Storage key: mondosupreme.theme.v2.
"""
from __future__ import print_function

import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEMES = ("light", "dark", "harbor", "warm", "retro")
STORAGE_KEY = "mondosupreme.theme.v2"
CSS_FILES = ("shell.css", "readable.css", "iphone.css")

RULE_RE = re.compile(r"(?P<sel>[^{}]+)\{(?P<body>[^{}]*)\}", re.S)
DECL_RE = re.compile(r"(--)?([A-Za-z0-9_-]+)\s*:\s*([^;]+)")
VAR_RE = re.compile(r"var\(\s*--([A-Za-z0-9_-]+)\s*(?:,\s*([^)]+))?\)")
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
RGB_RE = re.compile(
    r"^rgba?\(\s*([0-9.]+)\s*[, ]\s*([0-9.]+)\s*[, ]\s*([0-9.]+)"
    r"(?:\s*[,/]\s*([0-9.]+%?))?\s*\)$"
)
RGB_SPACE_RE = re.compile(
    r"^rgba?\(\s*([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)"
    r"(?:\s*/\s*([0-9.]+%?))?\s*\)$"
)
COLOR_MAP_RE = re.compile(
    r"var\s+colors\s*=\s*\{([^}]+)\}",
    re.S,
)
COLOR_ENTRY_RE = re.compile(
    r"""([A-Za-z]+)\s*:\s*['"]([^'"]+)['"]"""
)
MEDIA_SCHEME_RE = re.compile(
    r"prefers-color-scheme\s*:\s*(light|dark)",
    re.I,
)


def read(path):
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def strip_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def parse_color(value):
    if not value:
        return None
    text = value.strip()
    hex_match = HEX_RE.match(text)
    if hex_match:
        raw = hex_match.group(1)
        if len(raw) == 3:
            raw = "".join(ch * 2 for ch in raw)
        rgb = tuple(int(raw[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        return rgb + (1.0,)
    rgb_match = RGB_RE.match(text) or RGB_SPACE_RE.match(text)
    if rgb_match:
        r, g, b = (float(rgb_match.group(i)) / 255.0 for i in (1, 2, 3))
        alpha = rgb_match.group(4)
        a = 1.0
        if alpha:
            a = float(alpha[:-1]) / 100.0 if alpha.endswith("%") else float(alpha)
        return (r, g, b, a)
    named = {"white": (1.0, 1.0, 1.0, 1.0), "black": (0.0, 0.0, 0.0, 1.0)}
    return named.get(text.lower())


def flatten(color, backdrop):
    r, g, b, a = color
    if a >= 0.999:
        return (r, g, b, 1.0)
    br, bg, bb = backdrop[:3]
    return (
        r * a + br * (1.0 - a),
        g * a + bg * (1.0 - a),
        b * a + bb * (1.0 - a),
        1.0,
    )


def to_hex(color):
    rgb = [max(0, min(255, int(round(c * 255.0)))) for c in color[:3]]
    return "#%02x%02x%02x" % tuple(rgb)


def resolve_value(value, tokens, seen=None):
    if value is None:
        return None
    seen = seen or set()
    text = value.strip()
    match = VAR_RE.fullmatch(text)
    if not match:
        found = VAR_RE.search(text)
        if found and text.lower().startswith(("var(",)):
            match = found
        else:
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


def first_color_token(value):
    if not value:
        return None
    text = value.strip()
    if text in ("none", "transparent", "inherit", "initial", "unset"):
        return text
    if parse_color(text) or text.startswith("var("):
        return text
    # background shorthand: take the first color-like token.
    for piece in re.findall(
        r"var\([^)]+\)|rgba?\([^)]+\)|#[0-9a-fA-F]{3,8}|[A-Za-z]+",
        text,
    ):
        if parse_color(piece) or piece.startswith("var("):
            return piece
    return text.split()[0]


def selector_parts(selector):
    return [" ".join(part.split()) for part in selector.split(",") if part.strip()]


def selector_applies_to_nav(selector, theme):
    """True when this selector paints .studio-nav for the named theme."""
    for part in selector_parts(selector):
        if ".studio-nav" not in part:
            continue
        # Skip hide/print rules and nested descendants such as .studio-nav a.
        compact = part.replace(" ", "")
        if compact.endswith(".studio-nav") or compact.endswith(".studio-nav{"):
            target = True
        elif re.search(r"\.studio-nav$", compact):
            target = True
        else:
            target = False
        if not target:
            continue
        theme_match = re.search(r'html\[data-theme="([^"]+)"\]', part)
        if theme_match and theme_match.group(1) != theme:
            continue
        if "html[data-theme]" in part and not theme_match:
            return True
        if theme_match:
            return True
        if "data-theme" not in part:
            return True
    return False


def token_selector_applies(selector, theme):
    for part in selector_parts(selector):
        if part in (":root", "html"):
            return True
        if part == "html[data-theme]":
            return True
        match = re.fullmatch(r'html\[data-theme="([^"]+)"\]', part)
        if match and match.group(1) == theme:
            return True
    return False


def specificity(selector):
    text = " ".join(selector.split())
    ids = len(re.findall(r"#[A-Za-z0-9_-]+", text))
    classes = len(re.findall(r"\.[A-Za-z0-9_-]+|\[[^\]]+\]|:[A-Za-z-]+", text))
    stripped = re.sub(
        r"\.[A-Za-z0-9_-]+|\[[^\]]+\]|:[A-Za-z-]+|#[A-Za-z0-9_-]+",
        " ",
        text,
    )
    elements = len(re.findall(r"[A-Za-z][A-Za-z0-9-]*", stripped))
    return (ids, classes, elements)


def parse_rules(css):
    rules = []
    # Drop @media blocks' wrappers by keeping inner rules; skip @keyframes bodies
    # that use from/to. Nested @media is flattened: we ignore prefers-contrast
    # overrides so the default nav color is what theme-color must match.
    cleaned = strip_comments(css)
    cleaned = re.sub(
        r"@media\s*\(\s*prefers-contrast\s*:\s*more\s*\)\s*\{(?:[^{}]|\{[^{}]*\})*\}",
        "",
        cleaned,
        flags=re.S,
    )
    cleaned = re.sub(r"@media[^{]+\{", "", cleaned)
    cleaned = cleaned.replace("@supports not (zoom:1){", "")
    for match in RULE_RE.finditer(cleaned):
        selector = " ".join(match.group("sel").split())
        if selector.startswith("@") or selector in ("from", "to"):
            continue
        body = match.group("body")
        decls = []
        for custom, name, value in DECL_RE.findall(body):
            important = "!important" in value
            clean = value.replace("!important", "").strip()
            prop = ("--" + name) if custom else name.strip().lower()
            decls.append((prop, clean, important))
        rules.append((selector, decls))
    return rules


def collect_tokens(rules, theme):
    tokens = {}
    for selector, decls in rules:
        if not token_selector_applies(selector, theme):
            continue
        for prop, value, _important in decls:
            if prop.startswith("--"):
                tokens[prop[2:]] = value
    return tokens


def winning_nav_background(rules, theme, tokens):
    winner = None
    winner_important = False
    winner_spec = (-1, -1, -1)
    winner_sel = None
    for selector, decls in rules:
        matched = None
        for part in selector_parts(selector):
            if selector_applies_to_nav(part, theme):
                matched = part
                break
        if not matched:
            continue
        spec = specificity(matched)
        for prop, value, important in decls:
            if prop not in ("background", "background-color"):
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
            if better:
                winner = value
                winner_important = important
                winner_spec = spec
                winner_sel = matched
    raw = first_color_token(winner) if winner else None
    resolved = resolve_value(raw, tokens) if raw else None
    return resolved, winner_sel, winner


def parse_theme_boot_colors(text):
    match = COLOR_MAP_RE.search(text)
    if not match:
        return None
    colors = {}
    for name, value in COLOR_ENTRY_RE.findall(match.group(1)):
        colors[name] = value.strip()
    return colors


class ThemeColorParser(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self)
        self.metas = []
        self.loads_boot = False

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "meta" and data.get("name", "").lower() == "theme-color":
            self.metas.append(
                {
                    "content": (data.get("content") or "").strip(),
                    "media": (data.get("media") or "").strip(),
                }
            )
        if tag == "script":
            src = data.get("src") or ""
            if "theme-boot.js" in src:
                self.loads_boot = True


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


def expected_static(meta, colors):
    media = meta["media"]
    if not media:
        return colors["light"], "default"
    scheme = MEDIA_SCHEME_RE.search(media)
    if not scheme:
        return colors["light"], "default"
    key = scheme.group(1).lower()
    return colors[key], key


def rendered_nav_hex(css_color, tokens):
    parsed = parse_color(css_color) if css_color else None
    if not parsed:
        return None, css_color
    bg_raw = resolve_value(tokens.get("bg", "#ffffff"), tokens)
    backdrop = parse_color(bg_raw) or (1.0, 1.0, 1.0, 1.0)
    rendered = flatten(parsed, backdrop)
    return to_hex(rendered), css_color


def main():
    failures = []
    boot_path = os.path.join(ROOT, "theme-boot.js")
    boot_colors = parse_theme_boot_colors(read(boot_path))
    print("Theme-color check (%s)" % STORAGE_KEY)
    if not boot_colors:
        print("FAIL  theme-boot.js: could not parse var colors = { ... }")
        return 1

    css = "\n".join(
        read(os.path.join(ROOT, name))
        for name in CSS_FILES
        if os.path.isfile(os.path.join(ROOT, name))
    )
    rules = parse_rules(css)

    print("")
    print("== nav background vs theme-boot.js ==")
    nav_hex = {}
    for theme in THEMES:
        tokens = collect_tokens(rules, theme)
        resolved, selector, raw_decl = winning_nav_background(rules, theme, tokens)
        rendered, css_shown = rendered_nav_hex(resolved, tokens)
        boot = boot_colors.get(theme)
        boot_parsed = parse_color(boot) if boot else None
        boot_hex = to_hex(boot_parsed) if boot_parsed else None
        nav_hex[theme] = rendered
        ok = bool(rendered and boot_hex and rendered == boot_hex)
        print(
            "  %s  %s  nav %s -> %s  theme-boot %s  [%s]"
            % (
                "PASS" if ok else "FAIL",
                theme,
                css_shown,
                rendered,
                boot,
                selector or "no .studio-nav background",
            )
        )
        if theme not in boot_colors:
            failures.append("theme-boot.js: missing color for %s" % theme)
        elif not rendered:
            failures.append(
                "%s: could not resolve .studio-nav background (%s / %s)"
                % (theme, raw_decl, resolved)
            )
        elif boot_hex != rendered:
            failures.append(
                "%s: theme-boot.js %s != rendered .studio-nav %s (CSS %s)"
                % (theme, boot, rendered, css_shown)
            )

    extra = sorted(set(boot_colors) - set(THEMES))
    if extra:
        failures.append("theme-boot.js: unexpected theme keys %s" % ", ".join(extra))

    light = nav_hex.get("light")
    dark = nav_hex.get("dark")
    expected_runtime = {
        "light": light,
        "dark": dark,
        "harbor": nav_hex.get("harbor"),
        "warm": nav_hex.get("warm"),
        "retro": nav_hex.get("retro"),
    }

    print("")
    print("== static HTML meta theme-color ==")
    html_count = 0
    meta_count = 0
    for path in html_files():
        parser = ThemeColorParser()
        parser.feed(read(path))
        parser.close()
        page = rel(path)
        if not parser.metas and not parser.loads_boot:
            continue
        html_count += 1
        if parser.loads_boot and not parser.metas:
            failures.append("%s: loads theme-boot.js but has no meta theme-color" % page)
            print("  FAIL  %s  missing theme-color" % page)
            continue
        if not parser.metas:
            continue
        page_ok = True
        details = []
        for meta in parser.metas:
            meta_count += 1
            want, kind = expected_static(meta, expected_runtime)
            got_parsed = parse_color(meta["content"])
            got = to_hex(got_parsed) if got_parsed else None
            match = bool(want and got and got == want)
            details.append(
                "%s %s (want %s for %s)"
                % (meta["content"] or "(empty)", "OK" if match else "BAD", want, kind)
            )
            if not match:
                page_ok = False
                failures.append(
                    "%s: meta theme-color %s != %s (%s)"
                    % (page, meta["content"], want, kind)
                )
        print("  %s  %s  %s" % ("PASS" if page_ok else "FAIL", page, "; ".join(details)))

    print("")
    print("Checked %d HTML files, %d theme-color metas." % (html_count, meta_count))
    if failures:
        print("Theme-color check failed: %d problem(s)" % len(failures))
        for line in failures:
            print("  " + line)
        return 1
    print(
        "Theme-color check passed: theme-boot.js and static metas match "
        "the rendered .studio-nav background for all 5 themes."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
