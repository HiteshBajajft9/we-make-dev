"""The WinterListings item contract (AGENTS.md §3A), shared by 05_assemble.py and seed_dynamodb.py."""
from __future__ import annotations

from common import CITIES

STAY_TYPES = {"1_month", "long_term", "buy"}
FURNISHING = {"furnished", "semi_furnished", "unfurnished", "unknown"}

# Key order in the output file = order in AGENTS.md.
FIELD_ORDER = [
    "city", "listing_id", "source_id", "listing_type", "stay_types", "title", "locality", "lat", "lng",
    "property_type", "bhk", "area_sqft", "furnishing", "is_furnished",
    "monthly_rent_inr", "short_term_eligible", "short_term_rent_inr", "sale_price_inr",
    "nearest_hospital_km", "nearest_hospital_name", "nearby_pois", "winter_historical", "winter_live",
]
POI_CATEGORIES = {"hospital", "station", "park"}
POI_KEYS = {"nearest_name", "nearest_km", "count_2km"}
HISTORICAL_KEYS = {"avg_pm25", "avg_aqi", "fog_days_per_winter", "avg_winter_rain_mm"}
LIVE_KEYS = {"as_of", "current_aqi", "current_pm25", "past_30d_avg_pm25", "forecast_7d_avg_pm25",
             "past_30d_fog_days", "forecast_16d_fog_days"}
NUM = (int, float)


def validate(item: dict) -> list[str]:
    """Return a list of problems (empty = valid)."""
    errs = []
    missing = [k for k in FIELD_ORDER if k not in item]
    if missing:
        return [f"missing keys {missing}"]
    if item["city"] not in CITIES:
        errs.append(f"unknown city {item['city']!r}")
    if not str(item["listing_id"]).startswith(CITIES.get(item["city"], {}).get("prefix", "?") + "_"):
        errs.append("listing_id prefix doesn't match city")
    if item["listing_type"] not in ("rent", "buy"):
        errs.append("listing_type must be rent|buy")
    if not item["stay_types"] or not set(item["stay_types"]) <= STAY_TYPES:
        errs.append(f"bad stay_types {item['stay_types']}")
    if item["furnishing"] not in FURNISHING:
        errs.append(f"bad furnishing {item['furnishing']}")
    if item["is_furnished"] != (item["furnishing"] == "furnished"):
        errs.append("is_furnished must equal furnishing == 'furnished'")
    for k in ("lat", "lng", "nearest_hospital_km"):
        if not isinstance(item[k], NUM):
            errs.append(f"{k} must be a number")
    if not isinstance(item["bhk"], int) or not 0 <= item["bhk"] <= 4:
        errs.append("bhk must be an int 0-4 (0 = studio / 1 RK)")
    if not item["title"] or not item["locality"] or not item["nearest_hospital_name"]:
        errs.append("title / locality / nearest_hospital_name must be non-empty")

    if item["listing_type"] == "rent":
        if not isinstance(item["monthly_rent_inr"], int) or item["sale_price_inr"] is not None:
            errs.append("rent needs monthly_rent_inr and sale_price_inr = null")
        if item["short_term_eligible"]:
            if not isinstance(item["short_term_rent_inr"], int) or "1_month" not in item["stay_types"]:
                errs.append("1-month eligible rent needs short_term_rent_inr and stay_types 1_month")
        elif item["short_term_rent_inr"] is not None or "1_month" in item["stay_types"]:
            errs.append("non-eligible rent must have short_term_rent_inr = null and no 1_month")
    else:
        if not isinstance(item["sale_price_inr"], int) or item["monthly_rent_inr"] is not None \
                or item["short_term_eligible"] or item["stay_types"] != ["buy"]:
            errs.append("buy needs sale_price_inr, null rents, short_term_eligible false, stay_types ['buy']")

    pois = item["nearby_pois"]
    if not isinstance(pois, dict) or set(pois) != POI_CATEGORIES:
        errs.append("nearby_pois must have exactly hospital / station / park")
    else:
        for cat, v in pois.items():
            if set(v) != POI_KEYS or not v["nearest_name"] or not isinstance(v["nearest_km"], NUM) \
                    or not isinstance(v["count_2km"], int):
                errs.append(f"nearby_pois.{cat} malformed")
        if (pois["hospital"]["nearest_name"], pois["hospital"]["nearest_km"]) != \
                (item["nearest_hospital_name"], item["nearest_hospital_km"]):
            errs.append("nearest_hospital_* must equal nearby_pois.hospital")

    if set(item["winter_historical"]) != HISTORICAL_KEYS:
        errs.append("winter_historical keys mismatch")
    elif any(not isinstance(v, NUM) for v in item["winter_historical"].values()):
        errs.append("winter_historical has nulls / non-numbers")
    if set(item["winter_live"]) != LIVE_KEYS:
        errs.append("winter_live keys mismatch")
    return errs
