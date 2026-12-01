#!/usr/bin/env python3
"""Validate planting/plants.json so a broken file cannot merge.

Rules are taken from the current file, which must pass:
- the file must parse as JSON
- crops[].months and seasons[].month must be integers 1-12
- vegetable names must be unique (herbs and flowers repeat by month
  on the calendar, so names are not unique across all crops)
- no two crops may share the same name, kind, and months
- each vegetable must have a seed with an https URL, except Strawberry,
  which may omit seed
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "planting" / "plants.json"
NO_SEED_VEGETABLES = frozenset({"strawberry"})


def is_month(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 12


def validate(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"{path}: could not parse JSON ({exc})"]

    if not isinstance(data, dict):
        return [f"{path}: top level must be an object"]

    sources = data.get("sources")
    if not isinstance(sources, list):
        errors.append("sources must be an array")

    seasons = data.get("seasons")
    if not isinstance(seasons, list):
        errors.append("seasons must be an array")
    else:
        for i, season in enumerate(seasons):
            if not isinstance(season, dict):
                errors.append(f"seasons[{i}] must be an object")
                continue
            month = season.get("month")
            if not is_month(month):
                label = season.get("id") or season.get("label") or i
                errors.append(f"seasons {label}: month must be an integer 1-12, got {month!r}")

    crops = data.get("crops")
    if not isinstance(crops, list):
        errors.append("crops must be an array")
        return errors

    veg_names: list[str] = []
    rows: list[tuple[str, str, tuple[int, ...]]] = []

    for i, crop in enumerate(crops):
        if not isinstance(crop, dict):
            errors.append(f"crops[{i}] must be an object")
            continue

        name = crop.get("name")
        kind = crop.get("kind")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"crops[{i}]: name must be a non-empty string")
            name = f"crops[{i}]"
        if not isinstance(kind, str) or not kind.strip():
            errors.append(f"{name}: kind must be a non-empty string")
            kind = ""

        months = crop.get("months")
        if not isinstance(months, list) or not months:
            errors.append(f"{name}: months must be a non-empty array of integers 1-12")
            month_tuple: tuple[int, ...] = ()
        elif not all(is_month(m) for m in months):
            errors.append(f"{name}: months must be integers 1-12, got {months!r}")
            month_tuple = ()
        else:
            month_tuple = tuple(months)

        if kind and month_tuple:
            rows.append((name, kind, month_tuple))

        if kind == "vegetable":
            veg_names.append(name)
            seed = crop.get("seed")
            allowed_empty = name.casefold() in NO_SEED_VEGETABLES
            if seed is None:
                if not allowed_empty:
                    errors.append(f"{name}: vegetable must have a seed with an https URL")
                continue
            if not isinstance(seed, dict):
                errors.append(f"{name}: seed must be an object with an https URL")
                continue
            url = seed.get("url")
            if not isinstance(url, str) or not url.startswith("https://"):
                errors.append(f"{name}: seed.url must be an https URL, got {url!r}")

    veg_counts = Counter(n.casefold() for n in veg_names)
    for key, count in sorted(veg_counts.items()):
        if count > 1:
            shown = next(n for n in veg_names if n.casefold() == key)
            errors.append(f"{shown}: vegetable name must be unique, found {count} times")

    row_counts = Counter(rows)
    for (name, kind, months), count in row_counts.items():
        if count > 1:
            errors.append(
                f"{name} ({kind}, months {list(months)}): duplicate crop row, found {count} times"
            )

    return errors


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    errors = validate(path)
    if errors:
        print(f"{path}: {len(errors)} error(s)", file=sys.stderr)
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    print(f"{path}: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
