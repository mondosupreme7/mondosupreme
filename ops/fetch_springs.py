#!/usr/bin/env python3
"""Rebuild springs/springs.json from the FDEP Florida Springs ArcGIS layer.

Python 3 standard library only.

  python3 ops/fetch_springs.py

Queries the public MapServer, pages with resultOffset until every record is
in, and writes a compact snapshot. County codes and magnitude codes are
normalized with the layer's own coded-value domains. Other fields are copied
as the source stored them.
"""
from __future__ import print_function

import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "springs", "springs.json")

REST = (
    "https://ca.dep.state.fl.us/arcgis/rest/services/OpenData/SPRINGS/MapServer/1"
)
QUERY = REST + "/query"
LANDING = "https://geodata.dep.state.fl.us/datasets/florida-springs"
ITEM = (
    "https://geodata.dep.state.fl.us/api/search/v1/collections/all/items/"
    "7aed4f92284e4948a43360c1d81a2e8a"
)
DATASET = "Florida Springs"
PAGE = 500
UA = "mondosupreme-springs-snapshot/1.0 (https://mondosupreme.com/springs/)"


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def query(params):
    return get_json(QUERY + "?" + urllib.parse.urlencode(params))


def domain_map(fields, name):
    for field in fields or []:
        if field.get("name") != name:
            continue
        domain = field.get("domain") or {}
        out = {}
        for item in domain.get("codedValues") or []:
            code = item.get("code")
            label = item.get("name")
            if code is None or label is None:
                continue
            out[str(code)] = str(label)
            out[str(label)] = str(label)
        return out
    return {}


def clean(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return value
    text = str(value).strip()
    return text


def plain_text(value):
    text = clean(value)
    if not text:
        return ""
    text = re.sub(r"(?i)<br\s*/?>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def normalize(value, mapping):
    text = clean(value)
    if text == "":
        return ""
    return mapping.get(str(text), str(text))


def coord(value):
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return number


def compact_spring(attrs, geom, counties, magnitudes):
    lat = coord(attrs.get("LAT_DD"))
    lon = coord(attrs.get("LON_DD"))
    if (lat is None or lon is None) and geom:
        lat = coord(geom.get("y"))
        lon = coord(geom.get("x"))
    row = {
        "id": attrs.get("OBJECTID"),
        "name": clean(attrs.get("SPRING_NAME")) or clean(attrs.get("STATION_NAME")),
        "station": clean(attrs.get("STATION_NAME")),
        "alias": clean(attrs.get("STN_ALIAS")),
        "waterbody": clean(attrs.get("WTRBDYNAME")),
        "county": normalize(attrs.get("COUNTY"), counties),
        "countyRaw": clean(attrs.get("COUNTY")),
        "magnitude": normalize(attrs.get("MAGNITUDE"), magnitudes),
        "magnitudeRaw": clean(attrs.get("MAGNITUDE")),
        "histMagnitude": normalize(attrs.get("HIST_MAG"), magnitudes),
        "groupMagnitude": normalize(attrs.get("GROUP_MAG"), magnitudes),
        "velocity": clean(attrs.get("VELOCITY")),
        "comments": clean(attrs.get("SPRG_COMMENTS")),
        "dataSrc": clean(attrs.get("DATA_SRC")),
        "dataRef": clean(attrs.get("DATA_REF")),
        "lat": lat,
        "lon": lon,
    }
    return row


def main():
    meta = get_json(REST + "?f=pjson")
    fields = meta.get("fields") or []
    counties = domain_map(fields, "COUNTY")
    magnitudes = domain_map(fields, "MAGNITUDE")
    license_text = plain_text(meta.get("copyrightText"))
    try:
        item = get_json(ITEM)
        props = item.get("properties") or {}
        portal_license = plain_text(props.get("licenseInfo"))
        if portal_license:
            license_text = portal_license
        access = plain_text(props.get("accessInformation"))
        if access and access not in license_text:
            license_text = (license_text + " " + access).strip()
    except Exception as exc:
        print("warning: could not read portal license: %s" % exc, file=sys.stderr)
    count_doc = query({"where": "1=1", "returnCountOnly": "true", "f": "json"})
    source_count = int(count_doc.get("count"))

    springs = []
    offset = 0
    while True:
        page = query({
            "where": "1=1",
            "outFields": "*",
            "returnGeometry": "true",
            "outSR": "4326",
            "orderByFields": "OBJECTID",
            "resultOffset": str(offset),
            "resultRecordCount": str(PAGE),
            "f": "json",
        })
        if page.get("error"):
            raise SystemExit("query error: %s" % page["error"])
        features = page.get("features") or []
        if not features:
            break
        for feat in features:
            springs.append(compact_spring(
                feat.get("attributes") or {},
                feat.get("geometry") or {},
                counties,
                magnitudes,
            ))
        offset += len(features)
        if len(features) < PAGE and not page.get("exceededTransferLimit"):
            break
        if offset >= source_count and not page.get("exceededTransferLimit"):
            break

    if len(springs) != source_count:
        print(
            "warning: pulled %d records; source count is %d"
            % (len(springs), source_count),
            file=sys.stderr,
        )

    pulled = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    doc = {
        "source": {
            "dataset": DATASET,
            "landingPage": LANDING,
            "restUrl": REST,
            "license": license_text,
            "pulled": pulled,
            "pulledTimeZone": "America/New_York",
            "count": source_count,
        },
        "springs": springs,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    print("wrote %s (%d springs, source count %d)" % (OUT, len(springs), source_count))
    return 0


if __name__ == "__main__":
    sys.exit(main())
