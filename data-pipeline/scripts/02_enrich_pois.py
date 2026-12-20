"""Step 2: nearby hospitals, stations and parks for every listing (OpenStreetMap Overpass, free, no key).

Reads  data/processed/01_sampled.json
Writes data/processed/02_pois.json
       (+ nearby_pois {hospital, station, park}, and nearest_hospital_name / nearest_hospital_km)

Exactly ONE combined Overpass POST per city (hospitals + railway/metro stations + parks), sent
one city after the other, never in parallel. Each city's box is padded by ~5 km so listings near
the edge still find their nearest POI. Responses are cached in data/cache/, so re-runs don't touch
Overpass at all. Distances are straight-line (Haversine) and computed locally.

Naming rules:
  * hospitals: unnamed ones and labs / doctor practices (often mis-tagged) are skipped
  * stations: unnamed ones are skipped
  * parks: unnamed parks count. If the nearest park is unnamed but a named park is at most
    PARK_NAME_SLACK_KM further away, the named one is reported; otherwise "Unnamed Park" with
    the true nearest distance.

Usage:  python scripts/02_enrich_pois.py [--refresh]
"""
from __future__ import annotations

import argparse
import json
import re
import time

import requests

from common import CITIES, HEADERS, PROCESSED_DIR, _cache_file, describe, haversine_km, read_json, write_json

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# Public mirror of the same OSM Overpass API, used only when the main server is at capacity.
OVERPASS_MIRRORS = [OVERPASS_URL, "https://overpass.kumi.systems/api/interpreter"]
PAD_DEG = 0.05            # ~5 km
COUNT_RADIUS_KM = 2.0
PARK_NAME_SLACK_KM = 0.3
CATEGORIES = ("hospital", "station", "park")
# OSM sometimes tags a doctor's practice or a lab as a hospital; those aren't useful here.
NOT_A_HOSPITAL = re.compile(
    r"^dr\.?\s|diagnostic|patholog|\blabs?\b|laboratory|dental|\bscan|imaging|x-?ray|blood bank"
    r"|^(metropolis|srl|thyrocare)\b(?!.*hospital)",
    re.IGNORECASE,
)
BUS_STOP = re.compile(r"\bbus\b", re.IGNORECASE)  # a few are mis-tagged as railway=station


def overpass_query(bbox: tuple[float, float, float, float]) -> str:
    s, w, n, e = bbox[0] - PAD_DEG, bbox[1] - PAD_DEG, bbox[2] + PAD_DEG, bbox[3] + PAD_DEG
    box = f"{s:.4f},{w:.4f},{n:.4f},{e:.4f}"
    return f"""[out:json][timeout:60];
(
  nwr["amenity"="hospital"]({box});
  nwr["railway"="station"]({box});
  nwr["leisure"="park"]({box});
);
out center;"""


def fetch_elements(city: str, refresh: bool, query: str | None = None) -> list[dict]:
    query = query or overpass_query(CITIES[city]["bbox"])
    cache_file = _cache_file(OVERPASS_URL, query)
    if cache_file.exists() and not refresh:
        print(f"  {city}: using cached Overpass response")
        return read_json(cache_file).get("elements", [])
    for attempt in range(6):
        wait = 20 * 2 ** (attempt // 2)  # backoff 20, 20, 40, 40, 80, 80 s
        url = OVERPASS_MIRRORS[attempt % len(OVERPASS_MIRRORS)]  # alternate main server / mirror
        print(f"  {city}: POST {url} (attempt {attempt + 1})")
        try:
            resp = requests.post(url, data={"data": query}, headers=HEADERS, timeout=120)
        except (requests.ConnectionError, requests.Timeout) as exc:
            print(f"  network error ({type(exc).__name__}), waiting {wait}s")
            time.sleep(wait)
            continue
        if resp.status_code in (429, 502, 503, 504):
            print(f"  HTTP {resp.status_code} (server busy), waiting {wait}s")
            time.sleep(wait)
            continue
        if resp.status_code != 200:
            raise RuntimeError(f"Overpass HTTP {resp.status_code}: {resp.text[:300]}")
        try:
            data = resp.json()
        except ValueError:  # busy servers sometimes answer 200 with an HTML/empty page
            print(f"  non-JSON reply ({resp.text[:120].strip()!r}), waiting {wait}s")
            time.sleep(wait)
            continue
        # Overpass can return HTTP 200 with a runtime error (e.g. timeout) in "remark".
        if data.get("remark"):
            raise RuntimeError(f"Overpass runtime error for {city}: {data['remark']}")
        cache_file.write_text(json.dumps(data), encoding="utf-8")
        return data.get("elements", [])
    raise RuntimeError(f"Overpass kept failing for {city}")


def split_categories(city: str, elements: list[dict]) -> dict[str, list[dict]]:
    pois = {c: [] for c in CATEGORIES}
    skipped = {"unnamed hospital": 0, "lab / doctor practice": 0, "unnamed station": 0,
               "bus stop": 0}
    for el in elements:
        tags = el.get("tags", {})
        lat = el.get("lat", el.get("center", {}).get("lat"))
        lng = el.get("lon", el.get("center", {}).get("lon"))
        if lat is None or lng is None:
            continue
        name = (tags.get("name:en") or tags.get("name") or "").strip()
        if tags.get("amenity") == "hospital":
            if not name:
                skipped["unnamed hospital"] += 1
            elif NOT_A_HOSPITAL.search(name):
                skipped["lab / doctor practice"] += 1
            else:
                pois["hospital"].append({"name": name, "lat": lat, "lng": lng})
        if tags.get("railway") == "station":
            if BUS_STOP.search(name or ""):
                skipped["bus stop"] += 1
            elif name:
                pois["station"].append({"name": name, "lat": lat, "lng": lng})
            else:
                skipped["unnamed station"] += 1
        if tags.get("leisure") == "park":
            pois["park"].append({"name": name or None, "lat": lat, "lng": lng})
    unnamed_parks = sum(1 for p in pois["park"] if not p["name"])
    print(f"  {city}: {len(pois['hospital'])} hospitals, {len(pois['station'])} stations, "
          f"{len(pois['park'])} parks ({unnamed_parks} unnamed); skipped {skipped}")
    return pois


def nearest(lat: float, lng: float, places: list[dict], category: str) -> dict:
    dists = sorted(((haversine_km(lat, lng, p["lat"], p["lng"]), p) for p in places), key=lambda x: x[0])
    if not dists:
        return {"nearest_name": None, "nearest_km": None, "count_2km": 0}
    km, best = dists[0]
    name = best["name"]
    if category == "park" and not name:
        named = next(((d, p) for d, p in dists if p["name"]), None)
        if named and named[0] - km <= PARK_NAME_SLACK_KM:
            km, name = named[0], named[1]["name"]
        else:
            name = "Unnamed Park"
    return {
        "nearest_name": name,
        "nearest_km": round(km, 2),
        "count_2km": sum(1 for d, _ in dists if d <= COUNT_RADIUS_KM),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="ignore the cached Overpass responses")
    args = ap.parse_args()

    listings = read_json(PROCESSED_DIR / "01_sampled.json")
    for i, city in enumerate(CITIES):
        if i:
            time.sleep(5)  # sequential + a pause between the two city queries
        pois = split_categories(city, fetch_elements(city, args.refresh))
        if not pois["hospital"]:
            raise SystemExit(f"no hospitals found for {city}; not writing output")
        mine = [x for x in listings if x["city"] == city]
        for item in mine:
            item["nearby_pois"] = {c: nearest(item["lat"], item["lng"], pois[c], c) for c in CATEGORIES}
            # Kept for backward compatibility (backend scoring reads these).
            item["nearest_hospital_name"] = item["nearby_pois"]["hospital"]["nearest_name"]
            item["nearest_hospital_km"] = item["nearby_pois"]["hospital"]["nearest_km"]
        for c in CATEGORIES:
            print(describe(f"{city} {c} nearest_km", [x["nearby_pois"][c]["nearest_km"] for x in mine]))
            print(describe(f"{city} {c} count_2km", [x["nearby_pois"][c]["count_2km"] for x in mine]))
        print(f"  {city}: listings whose nearest park is 'Unnamed Park': "
              f"{sum(1 for x in mine if x['nearby_pois']['park']['nearest_name'] == 'Unnamed Park')}")

    write_json(PROCESSED_DIR / "02_pois.json", listings)


if __name__ == "__main__":
    main()
