"""Step 2: add nearest_hospital_km / nearest_hospital_name.

ONE Overpass query per city (all hospitals in the bbox), then distances are computed
locally. Never call Overpass per user request (AGENTS.md §1).

Usage: python scripts/02_enrich_hospitals.py
"""
from __future__ import annotations

import argparse

from common import CITIES, PROCESSED_DIR, cached_get, haversine_km, read_json, write_json

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def fetch_hospitals(bbox: tuple) -> list[dict]:
    s, w, n, e = bbox
    query = (f'[out:json][timeout:180];'
             f'(node["amenity"="hospital"]({s},{w},{n},{e});'
             f' way["amenity"="hospital"]({s},{w},{n},{e});'
             f' relation["amenity"="hospital"]({s},{w},{n},{e}););out center tags;')
    data = cached_get(OVERPASS_URL, {"data": query}, sleep_s=5.0)
    hospitals = []
    for el in data.get("elements", []):
        name = el.get("tags", {}).get("name")
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lng = el.get("lon") or el.get("center", {}).get("lon")
        if name and lat and lng:
            hospitals.append({"name": name, "lat": float(lat), "lng": float(lng)})
    return hospitals


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(PROCESSED_DIR / "01_clean.json"))
    ap.add_argument("--output", default=str(PROCESSED_DIR / "02_hospitals.json"))
    args = ap.parse_args()

    listings = read_json(args.input)
    by_city = {city: fetch_hospitals(cfg["bbox"]) for city, cfg in CITIES.items()}
    for city, hs in by_city.items():
        print(f"{city}: {len(hs)} named hospitals")

    for item in listings:
        hospitals = by_city.get(item["city"], [])
        if not hospitals:
            continue
        best = min(hospitals, key=lambda h: haversine_km(item["lat"], item["lng"], h["lat"], h["lng"]))
        item["nearest_hospital_km"] = round(haversine_km(item["lat"], item["lng"], best["lat"], best["lng"]), 1)
        item["nearest_hospital_name"] = best["name"]
    write_json(args.output, listings)


if __name__ == "__main__":
    main()
