"""Step 6: where the places people name are ("near Cyber City", "working in Andheri").

Writes backend/src/areas.json: {city: {"Display name": [[lat, lng], ...]}}

Names come from OpenStreetMap (areas, stations, airports, colleges, malls, business parks and
main roads) plus the localities of our own listings. One Overpass POST per city, cached in
data/cache/, so the backend never calls Overpass. A road or a big area has several points and
the backend measures to the nearest one.

Usage:  python scripts/06_build_areas.py [--refresh]
"""
from __future__ import annotations

import argparse
import importlib
import json
import re
import time
from pathlib import Path

from common import CITIES, PROCESSED_DIR, haversine_km, read_json

pois = importlib.import_module("02_enrich_pois")
OUT = Path(__file__).resolve().parents[2] / "backend" / "src" / "areas.json"
PAD_DEG = 0.05
POINT_GAP_KM = 1.0  # roads and repeated names: keep points at least this far apart
MAX_POINTS = 12
# The same name is often tagged several times; the first kind found wins.
KINDS = ("listing", "place", "station", "landmark", "road")
PLACE = "suburb|neighbourhood|quarter|locality|village|town"


def areas_query(city: str) -> str:
    s, w, n, e = CITIES[city]["bbox"]
    box = f"{s - PAD_DEG:.4f},{w - PAD_DEG:.4f},{n + PAD_DEG:.4f},{e + PAD_DEG:.4f}"
    return f"""[out:json][timeout:90];
(
  nwr["place"~"^({PLACE})$"]["name"]({box});
  nwr["railway"="station"]["name"]({box});
  nwr["aeroway"="aerodrome"]["name"]({box});
  nwr["amenity"~"^(university|college)$"]["name"]({box});
  nwr["shop"="mall"]["name"]({box});
  nwr["landuse"="commercial"]["name"]({box});
  way["highway"~"^(trunk|primary|secondary)$"]["name"]({box});
);
out center tags;"""


def kind_of(tags: dict) -> str:
    if tags.get("place"):
        return "place"
    if tags.get("railway") == "station":
        return "station"
    return "road" if tags.get("highway") else "landmark"


def names_of(tags: dict) -> set[str]:
    names = {tags.get(key, "") for key in ("name:en", "name", "short_name", "alt_name", "official_name")}
    names = {part.strip() for name in names for part in name.split(";")}
    return {n for n in names if n.isascii() and 3 <= len(n) <= 60 and re.search(r"[A-Za-z]{2}", n)}


def key_of(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    listings = read_json(PROCESSED_DIR / "enriched_listings.json")
    out = {}
    for i, city in enumerate(CITIES):
        if i:
            time.sleep(5)
        found: dict[str, dict] = {}

        def add(name: str, kind: str, lat: float, lng: float) -> None:
            entry = found.setdefault(key_of(name), {"name": name, "kind": kind, "points": []})
            if KINDS.index(kind) < KINDS.index(entry["kind"]):
                entry.update(name=name, kind=kind, points=[])
            elif kind != entry["kind"]:
                return
            near = any(haversine_km(lat, lng, *p) < POINT_GAP_KM for p in entry["points"])
            if not near and len(entry["points"]) < MAX_POINTS:
                entry["points"].append([round(lat, 4), round(lng, 4)])

        for item in listings:
            if item["city"] == city:
                locality = item["locality"].split(",")[0].strip()
                add(re.sub(r"\s+(?:Gurgaon|Mumbai)$", "", locality), "listing", item["lat"], item["lng"])
        for el in pois.fetch_elements(city, args.refresh, areas_query(city)):
            lat = el.get("lat", el.get("center", {}).get("lat"))
            lng = el.get("lon", el.get("center", {}).get("lon"))
            tags = el.get("tags", {})
            if lat is not None and not pois.BUS_STOP.search(tags.get("name", "")):
                for name in names_of(tags):
                    add(name, kind_of(tags), lat, lng)
        out[city] = {e["name"]: e["points"] for e in sorted(found.values(), key=lambda e: e["name"].lower())}
        kinds = {k: sum(e["kind"] == k for e in found.values()) for k in KINDS}
        print(f"  {city}: {len(found)} names {kinds}")
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
