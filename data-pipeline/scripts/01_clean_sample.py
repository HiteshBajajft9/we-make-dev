"""Step 1: clean the 99acres Kaggle CSVs and pick a small, demo-ready sample.

Reads  data/raw/gurgaon_10k.csv, data/raw/mumbai.csv, data/raw/facets/facets/*.csv
Writes data/processed/01_sampled.json   (~50 listings per city, no API calls)

Per city: 15 rentals that qualify for a 1-month winter stay, 10 that don't (to test strict
filters), and 25 listings for sale. Fixed random seed, so everyone gets the same sample.

Never copies dealer names, phone numbers, photos, descriptions or other contact fields.

Usage:  python scripts/01_clean_sample.py [--seed 42]
"""
from __future__ import annotations

import argparse
import ast
import csv
import random
import re
import sys
from collections import Counter, defaultdict

from common import CITIES, FACETS_DIR, PROCESSED_DIR, RAW_DIR, write_json

csv.field_size_limit(sys.maxsize)

SHORT_TERM_MULTIPLIER = 1.25  # 1-month premium over long-term rent (documented assumption)
PER_CITY = {"rent_eligible": 15, "rent_other": 10, "buy": 25}
MAX_PER_LOCALITY = 2          # per bucket, so the map isn't one cluster
RENT_RANGE = (5_000, 300_000)            # INR / month
SALE_RANGE = (2_000_000, 200_000_000)    # INR 20 L .. 20 Cr
AREA_RANGE = (150, 10_000)               # sq ft
PRICE_SENTINEL = "2147483647"            # int32 overflow junk in the dump

KEEP_TYPES = {  # facet label -> short word for titles
    "Residential Apartment": "Flat",
    "Independent/Builder Floor": "Builder Floor",
    "Independent House/Villa": "Villa",
    "Studio Apartment": "Studio",
    "Serviced Apartments": "Serviced Apartment",
}
FURNISH_NORMAL = {"Furnished": "furnished", "Semifurnished": "semi_furnished", "Unfurnished": "unfurnished"}
FURNISH_TITLE = {"furnished": "Furnished", "semi_furnished": "Semi-furnished", "unfurnished": "Unfurnished", "unknown": ""}

# Mumbai CSV "CITY" is a zone. Core zones get ", Mumbai"; others keep their own name.
MUMBAI_ZONE_SUFFIX = {
    "South Mumbai": "Mumbai", "Central Mumbai suburbs": "Mumbai", "Mumbai Andheri-Dahisar": "Mumbai",
    "Mumbai Harbour": "Mumbai", "Mumbai South West": "Mumbai",
    "Thane": "Thane", "Navi Mumbai": "Navi Mumbai", "Mira Road And Beyond": "Mira Road",
}  # "Mumbai Beyond Thane" (Kalyan, Karjat, ...) is intentionally left out.


def load_facet(name: str) -> dict[int, str]:
    with open(FACETS_DIR / f"{name}.csv", newline="", encoding="utf-8") as f:
        return {int(r["id"]): r["label"].strip() for r in csv.DictReader(f) if r["id"].strip().isdigit()}


def parse_price_text(text: str) -> float | None:
    """'43,500' -> 43500, '1.3 Cr' -> 13000000, '90.99 L' -> 9099000.

    A degenerate range like '5.61  - 5.61 Cr' counts as one price; real ranges and
    'Price on Request' -> None.
    """
    t = text.replace(",", "").strip()
    m = re.fullmatch(r"([\d.]+)(?:\s*-\s*([\d.]+))?\s*(Cr|L|K)?", t, flags=re.I)
    if not m or (m.group(2) and m.group(1) != m.group(2)):
        return None
    mult = {"cr": 1e7, "l": 1e5, "k": 1e3}.get((m.group(3) or "").lower(), 1)
    return float(m.group(1)) * mult


def parse_area(text: str) -> int | None:
    m = re.match(r"\s*([\d.,]+)", text or "")
    if not m:
        return None
    try:
        return int(float(m.group(1).replace(",", "")))
    except ValueError:
        return None


def parse_latlng(map_details: str) -> tuple[float, float] | None:
    try:
        d = ast.literal_eval(map_details)
        return float(d["LATITUDE"]), float(d["LONGITUDE"])
    except Exception:
        return None


def locality_for(city: str, row: dict) -> str | None:
    if city == "Gurgaon":
        name = (row.get("LOCALITY_WO_CITY") or "").strip()
        return f"{name}, Gurgaon" if name else None
    zone = row["CITY"].strip()
    suffix = MUMBAI_ZONE_SUFFIX.get(zone)
    if suffix is None:
        return None
    try:
        name = (ast.literal_eval(row["location"]).get("LOCALITY_NAME") or "").strip()
    except Exception:
        name = ""
    if not name:
        return None
    return name if suffix.lower() in name.lower() else f"{name}, {suffix}"


def bhk_for(row: dict) -> int | None:
    heading = row.get("PROP_HEADING", "")
    if row["PROPERTY_TYPE"] == "Studio Apartment" or re.search(r"\b1\s*RK\b|studio", heading, re.I):
        return 0  # studio / 1 RK, even when BEDROOM_NUM is 0, 1 or blank
    try:
        return int(float(row["BEDROOM_NUM"]))
    except ValueError:
        return None


def clean_city(city: str, furnish_map: dict[int, str], valid_types: set[str]):
    cfg = CITIES[city]
    s, w, n, e = cfg["bbox"]
    drops = Counter()
    price_checks = []
    out, seen_ids, seen_keys = [], set(), set()

    with open(RAW_DIR / cfg["csv"], newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        pref = row["PREFERENCE"]
        if pref not in ("R", "S"):
            drops["not rent/sale (e.g. PG beds)"] += 1
            continue
        ptype = row["PROPERTY_TYPE"].strip()
        if ptype not in KEEP_TYPES or ptype not in valid_types:
            drops["property type (land, farm house)"] += 1
            continue
        if row["PROP_ID"] in seen_ids:
            drops["duplicate PROP_ID"] += 1
            continue
        latlng = parse_latlng(row["MAP_DETAILS"])
        if not latlng or not (s <= latlng[0] <= n and w <= latlng[1] <= e):
            drops["coords missing / outside city box"] += 1
            continue
        locality = locality_for(city, row)
        if not locality:
            drops["locality missing / zone excluded"] += 1
            continue
        bhk = bhk_for(row)
        if bhk is None or bhk > 4:
            drops["bhk blank or > 4"] += 1
            continue

        # Price: MIN_PRICE must be a single number that agrees with the PRICE display text.
        lo, hi = row["MIN_PRICE"].strip(), row["MAX_PRICE"].strip()
        if lo != hi or lo in ("", "0", PRICE_SENTINEL):
            drops["price range / on request / junk"] += 1
            continue
        price = float(lo)
        shown = parse_price_text(row["PRICE"])
        if shown is None or abs(price - shown) > 0.02 * shown:
            drops["MIN_PRICE disagrees with PRICE text"] += 1
            continue
        price_checks.append((pref, row["PRICE"], int(price)))
        lo_ok, hi_ok = RENT_RANGE if pref == "R" else SALE_RANGE
        if not lo_ok <= price <= hi_ok:
            drops["price outside sane range"] += 1
            continue

        area = parse_area(row["AREA"])
        if area is None or not AREA_RANGE[0] <= area <= AREA_RANGE[1]:
            drops["area missing / outside range"] += 1
            continue

        try:
            furnish_code = int(float(row["FURNISH"]))
        except ValueError:
            furnish_code = 0
        furnishing = FURNISH_NORMAL.get(furnish_map.get(furnish_code, ""), "unknown")

        key = (round(latlng[0], 4), round(latlng[1], 4), int(price), bhk, ptype)
        if key in seen_keys:
            drops["duplicate (same spot, price, bhk)"] += 1
            continue
        seen_ids.add(row["PROP_ID"])
        seen_keys.add(key)

        is_rent = pref == "R"
        eligible = is_rent and furnishing in ("furnished", "semi_furnished") and bhk <= 2
        words = [FURNISH_TITLE[furnishing], "Studio"] if bhk == 0 else [f"{bhk}BHK", FURNISH_TITLE[furnishing], KEEP_TYPES[ptype]]
        title = " ".join(x for x in words if x) + f" in {locality.split(',')[0]}"

        out.append({
            "city": city,
            "listing_id": None,  # assigned after sampling
            "source_id": row["PROP_ID"],
            "listing_type": "rent" if is_rent else "buy",
            "stay_types": (["1_month", "long_term"] if eligible else ["long_term"]) if is_rent else ["buy"],
            "title": title,
            "locality": locality,
            "lat": round(latlng[0], 6),
            "lng": round(latlng[1], 6),
            "property_type": ptype,
            "bhk": bhk,
            "area_sqft": area,
            "furnishing": furnishing,
            "is_furnished": furnishing == "furnished",
            "monthly_rent_inr": int(price) if is_rent else None,
            "short_term_eligible": eligible,
            "short_term_rent_inr": int(round(price * SHORT_TERM_MULTIPLIER / 100) * 100) if eligible else None,
            "sale_price_inr": int(price) if not is_rent else None,
        })
    return rows, out, drops, price_checks


def pick(pool: list[dict], k: int, rng: random.Random, locality_count: Counter) -> list[dict]:
    rng.shuffle(pool)
    chosen = []
    for item in pool:
        if len(chosen) == k:
            break
        if locality_count[item["locality"]] >= MAX_PER_LOCALITY:
            continue
        locality_count[item["locality"]] += 1
        chosen.append(item)
    return chosen


def sample_city(clean: list[dict], rng: random.Random) -> list[dict]:
    rent_ok = [x for x in clean if x["listing_type"] == "rent" and x["short_term_eligible"]]
    rent_other = [x for x in clean if x["listing_type"] == "rent" and not x["short_term_eligible"]]
    buy = [x for x in clean if x["listing_type"] == "buy"]

    # Guarantee a few unfurnished rentals so strict "furnished only" filters have something to exclude.
    unfurnished = [x for x in rent_other if x["furnishing"] == "unfurnished"]
    other_rest = [x for x in rent_other if x["furnishing"] != "unfurnished"]
    counts = defaultdict(Counter)
    # Likewise a couple of studios / 1 RK (bhk 0) when the city has them.
    studios = [x for x in rent_ok if x["bhk"] == 0]
    a = pick(studios, 2, rng, counts["ok"])
    a += pick([x for x in rent_ok if x["bhk"] > 0], PER_CITY["rent_eligible"] - len(a), rng, counts["ok"])
    b = pick(unfurnished, 4, rng, counts["other"])
    b += pick(other_rest, PER_CITY["rent_other"] - len(b), rng, counts["other"])
    c = pick(buy, PER_CITY["buy"], rng, counts["buy"])
    return a + b + c


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    rng = random.Random(args.seed)

    furnish_map = load_facet("FURNISH")
    valid_types = set(load_facet("PROPERTY_TYPE").values())
    print(f"FURNISH facet: {furnish_map}  (code 0 / missing -> 'unknown')")

    sampled = []
    for city, cfg in CITIES.items():
        rows, clean, drops, checks = clean_city(city, furnish_map, valid_types)
        print(f"\n== {city}: {len(rows)} raw rows -> {len(clean)} clean")
        for reason, n in drops.most_common():
            print(f"   dropped {n:>6}  {reason}")
        print("   price scale check (PRICE text -> MIN_PRICE INR):")
        for pref in ("R", "S"):
            for p, text, val in [c for c in checks if c[0] == pref][:2]:
                print(f"     {p}  {text!r:>12} -> {val:,}")

        picked = sample_city(clean, rng)
        order = {"rent": 0, "buy": 1}
        picked.sort(key=lambda x: (order[x["listing_type"]], not x["short_term_eligible"], x["locality"]))
        for i, item in enumerate(picked, 1):
            item["listing_id"] = f"{cfg['prefix']}_{i:03d}"
        c = Counter((x["listing_type"], x["short_term_eligible"]) for x in picked)
        print(f"   sampled {len(picked)}: rent 1-month-eligible {c[('rent', True)]}, "
              f"rent other {c[('rent', False)]}, buy {c[('buy', False)]}, "
              f"localities {len({x['locality'] for x in picked})}")
        sampled += picked

    write_json(PROCESSED_DIR / "01_sampled.json", sampled)


if __name__ == "__main__":
    main()
