"""Step 1: Kaggle rent CSV -> cleaned listings with lat/lng.

Default column names match the Kaggle "House Rent Prediction Dataset"
(Posted On, BHK, Rent, Size, Floor, Area Type, Area Locality, City, Furnishing Status, ...).
Edit COLUMN_MAP if your CSV differs.

That dataset has no coordinates, so we geocode each locality:
  1. data/locality_coords.csv (manual overrides: locality,city,lat,lng) wins.
  2. Otherwise one cached Overpass lookup for a place node with that name inside the city bbox.
Rows that can't be geocoded are dropped (and listed so you can add overrides).

Usage:
  python scripts/01_clean_kaggle.py --csv data/raw/House_Rent_Dataset.csv --per-city 60
"""
from __future__ import annotations

import argparse
import csv
import re

import pandas as pd

from common import CITIES, PROCESSED_DIR, ROOT, cached_get, write_json

COLUMN_MAP = {
    "bhk": "BHK",
    "rent": "Rent",
    "locality": "Area Locality",
    "city": "City",
    "furnishing": "Furnishing Status",
}
SHORT_TERM_PREMIUM = 1.2  # 1-month stays cost ~20% more than monthly long-term rent (assumption)
OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def load_overrides() -> dict[tuple[str, str], tuple[float, float]]:
    path = ROOT / "data" / "locality_coords.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return {(r["city"], r["locality"].strip().lower()): (float(r["lat"]), float(r["lng"]))
                for r in csv.DictReader(f) if r.get("lat") and r.get("lng")}


def overpass_geocode(name: str, bbox: tuple) -> tuple[float, float] | None:
    s, w, n, e = bbox
    safe = re.sub(r'[^A-Za-z0-9 ]', "", name).strip()
    if len(safe) < 3:
        return None
    query = (f'[out:json][timeout:60];'
             f'(node["place"]["name"~"^{safe}$",i]({s},{w},{n},{e});'
             f' way["place"]["name"~"^{safe}$",i]({s},{w},{n},{e}););out center 1;')
    data = cached_get(OVERPASS_URL, {"data": query}, sleep_s=2.0)
    for el in data.get("elements", []):
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lng = el.get("lon") or el.get("center", {}).get("lon")
        if lat and lng:
            return float(lat), float(lng)
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--per-city", type=int, default=60, help="max listings per city (keep the demo small)")
    ap.add_argument("--no-geocode", action="store_true", help="only use locality_coords.csv")
    args = ap.parse_args()

    df = pd.read_csv(args.csv).rename(columns={v: k for k, v in COLUMN_MAP.items()})
    overrides = load_overrides()
    out, missing = [], set()

    for city, cfg in CITIES.items():
        rows = df[df["city"].isin(cfg["kaggle_names"])].dropna(subset=["bhk", "rent", "locality"])
        rows = rows[(rows["rent"] >= 5000) & (rows["rent"] <= 150000)]  # drop obvious outliers
        n = 0
        for _, r in rows.iterrows():
            if n >= args.per_city:
                break
            locality = str(r["locality"]).strip()
            key = (city, locality.lower())
            coords = overrides.get(key)
            if not coords and not args.no_geocode:
                coords = overpass_geocode(locality.split(",")[0], cfg["bbox"])
            if not coords:
                missing.add(key)
                continue
            n += 1
            furnishing = str(r.get("furnishing", "")).strip()
            bhk, rent = int(r["bhk"]), int(r["rent"])
            out.append({
                "city": city,
                "listing_id": f"{cfg['prefix']}_{n:03d}",
                "title": f"{bhk}BHK {furnishing or 'Flat'} in {locality.split(',')[0]}",
                "locality": locality,
                "lat": round(coords[0], 5),
                "lng": round(coords[1], 5),
                "monthly_rent_inr": rent,
                "short_term_rent_inr": int(round(rent * SHORT_TERM_PREMIUM, -2)),
                "is_furnished": furnishing.lower() == "furnished",
                "bhk": bhk,
            })
        print(f"{city}: {n} listings")

    if missing:
        print(f"{len(missing)} localities not geocoded; add them to data/locality_coords.csv:")
        for city, loc in sorted(missing)[:30]:
            print(f"  {city},{loc}")
    write_json(PROCESSED_DIR / "01_clean.json", out)


if __name__ == "__main__":
    main()
