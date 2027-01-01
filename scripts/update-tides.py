#!/usr/bin/env python3
"""Publish NOAA tide predictions as same-origin JSON for the tide fallback.

Writes tides/data/<station>.json with high/low and 30-minute predictions from
yesterday through six days ahead, plus the latest water level and water
temperature when the station reports them. Pages try NOAA first and read this
file only when NOAA fails (tides/fallback.js).

If NOAA does not answer, the existing file is kept and the script exits 0 so
the last good copy stays published. Python 3 standard library only.
"""
from __future__ import print_function

import datetime
import json
import os
import sys
import urllib.parse
import urllib.request

STATIONS = ["8721604"]  # Trident Pier, Port Canaveral
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"


def get(params):
    url = BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "mondosupreme-tides (https://mondosupreme.com/tides/)"})
    last = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return json.loads(res.read().decode("utf-8"))
        except Exception as err:  # noqa: BLE001
            last = err
    raise RuntimeError("NOAA request failed: %s" % last)


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build(station):
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).date()
    begin = (today - datetime.timedelta(days=1)).strftime("%Y%m%d")
    end = (today + datetime.timedelta(days=6)).strftime("%Y%m%d")
    common = {
        "station": station, "datum": "MLLW", "time_zone": "lst_ldt",
        "units": "english", "format": "json",
    }
    out = {"station": station, "generated": now_iso(), "predictions": {}, "observations": {}}
    for interval in ("hilo", "30"):
        data = get(dict(common, product="predictions", interval=interval, begin_date=begin, end_date=end))
        rows = data.get("predictions") if isinstance(data, dict) else None
        if not rows:
            raise RuntimeError("no %s predictions: %s" % (interval, data))
        out["predictions"][interval] = {"savedAt": out["generated"], "predictions": rows}
    for product in ("water_level", "water_temperature"):
        try:
            data = get(dict(common, product=product, date="latest"))
        except Exception:  # noqa: BLE001
            data = None
        if isinstance(data, dict) and data.get("data"):
            out["observations"][product] = {"savedAt": out["generated"], "data": data["data"]}
            if data.get("metadata"):
                out["metadata"] = data["metadata"]
    out["begin"] = begin
    out["end"] = end
    return out


def main():
    status = 0
    for station in STATIONS:
        path = os.path.join(ROOT, "tides", "data", station + ".json")
        try:
            fresh = build(station)
        except Exception as err:  # noqa: BLE001
            print("Keeping existing %s: %s" % (path, err))
            continue
        old = None
        if os.path.exists(path):
            try:
                with open(path) as fh:
                    old = json.load(fh)
            except Exception:  # noqa: BLE001
                old = None
        if old:
            # Keep the last observation if the station did not report one today.
            for product, value in (old.get("observations") or {}).items():
                fresh["observations"].setdefault(product, value)
            if "metadata" not in fresh and "metadata" in old:
                fresh["metadata"] = old["metadata"]
            strip = lambda d: {k: v for k, v in d.items() if k not in ("generated",)}
            same_pred = old.get("predictions") and all(
                (old["predictions"].get(k) or {}).get("predictions") == fresh["predictions"][k]["predictions"]
                for k in fresh["predictions"])
            same_obs = {k: v.get("data") for k, v in (old.get("observations") or {}).items()} == \
                {k: v.get("data") for k, v in fresh["observations"].items()}
            if same_pred and same_obs and old.get("begin") == fresh["begin"]:
                print("No change for %s" % station)
                continue
            del strip
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            json.dump(fresh, fh, separators=(",", ":"))
            fh.write("\n")
        print("Wrote %s" % path)
    return status


if __name__ == "__main__":
    sys.exit(main())
