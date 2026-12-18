"""Step 5: validate everything and write the final file the team uses.

Reads  data/processed/04_live.json
Writes data/processed/enriched_listings.json   (committed to git; ~100 items)

Refuses to write if any record breaks the contract in schema.py / AGENTS.md §3A.

Usage:  python scripts/05_assemble.py
"""
from __future__ import annotations

from collections import Counter

from common import CITIES, ENRICHED_FILE, PROCESSED_DIR, describe, read_json, write_json
from schema import FIELD_ORDER, validate


def main() -> None:
    listings = read_json(PROCESSED_DIR / "04_live.json")
    items = [{k: x[k] for k in FIELD_ORDER} for x in listings]

    problems = {x["listing_id"]: validate(x) for x in items}
    problems = {k: v for k, v in problems.items() if v}
    ids = Counter((x["city"], x["listing_id"]) for x in items)
    dupes = [k for k, n in ids.items() if n > 1]
    if problems or dupes:
        for lid, errs in problems.items():
            print(f"  {lid}: {errs}")
        raise SystemExit(f"{len(problems)} invalid records, {len(dupes)} duplicate keys; not writing")

    items.sort(key=lambda x: (x["city"], x["listing_id"]))
    print("Counts:")
    for city in CITIES:
        cs = [x for x in items if x["city"] == city]
        c = Counter((x["listing_type"], x["short_term_eligible"]) for x in cs)
        print(f"  {city:<8} total {len(cs)}: rent {c[('rent', True)] + c[('rent', False)]} "
              f"(1-month eligible {c[('rent', True)]}, not {c[('rent', False)]}), buy {c[('buy', False)]}")

    print("\nMetrics by city:")
    for city in CITIES:
        cs = [x for x in items if x["city"] == city]
        rents = [x for x in cs if x["listing_type"] == "rent"]
        print(f" {city}")
        print(describe("nearest_hospital_km", [x["nearest_hospital_km"] for x in cs]))
        print(describe("monthly_rent_inr (k)", [x["monthly_rent_inr"] / 1000 for x in rents]))
        print(describe("sale_price_inr (lakh)", [x["sale_price_inr"] / 1e5 for x in cs if x["sale_price_inr"]]))
        for k in ("avg_pm25", "avg_aqi", "fog_days_per_winter", "avg_winter_rain_mm"):
            print(describe(f"hist.{k}", [x["winter_historical"][k] for x in cs]))
        for k in ("current_aqi", "current_pm25", "past_30d_avg_pm25", "forecast_7d_avg_pm25",
                  "past_30d_fog_days", "forecast_16d_fog_days"):
            print(describe(f"live.{k}", [x["winter_live"][k] for x in cs]))

    write_json(ENRICHED_FILE, items)


if __name__ == "__main__":
    main()
