"""Strict filtering + soft scoring. Formulas documented in API_CONTRACT.md."""
from __future__ import annotations

import areas
import places

DEFAULT_WEIGHTS = {"aqi": 0.5, "fog": 0.3, "rain": 0.2}
UNMENTIONED_SHARE = 0.07  # of the match score, for each thing the user did not mention
PRICE_FIELDS = {
    "1_month": "short_term_rent_inr",
    "long_term": "monthly_rent_inr",
    "buy": "sale_price_inr",
}


def _clamp(x: float) -> int:
    return int(round(max(0.0, min(100.0, x))))


def _stay_type(value: str) -> str:
    return "1_month" if value == "short_term" else value


def price_for_stay_type(listing: dict, stay_type: str) -> int | float | None:
    field = PRICE_FIELDS.get(_stay_type(stay_type))
    return listing.get(field) if field else None


def _component(value, formula) -> int:
    return 50 if value is None else _clamp(formula(value))


def winter_score(listing: dict, stay_type: str, weights: dict | None = None) -> dict:
    w = weights or DEFAULT_WEIGHTS
    hist = listing.get("winter_historical") or {}
    live = listing.get("winter_live") or {}
    stay_type = _stay_type(stay_type)
    if stay_type == "1_month":
        pm_values = [
            value for value in (
                live.get("forecast_7d_avg_pm25"),
                live.get("past_30d_avg_pm25"),
            )
            if value is not None
        ]
        pm25 = sum(pm_values) / len(pm_values) if pm_values else None
        fog_days = live.get("forecast_16d_fog_days")
        fog = _component(fog_days, lambda value: 100 * (1 - value / 10))
        basis = "live_forecast"
    else:
        pm25 = hist.get("avg_pm25")
        fog_days = hist.get("fog_days_per_winter")
        fog = _component(fog_days, lambda value: 100 * (1 - value / 60))
        basis = "historical_3yr"
    aqi = _component(pm25, lambda value: 100 * (1 - (value - 15) / 235))
    rain = _component(hist.get("avg_winter_rain_mm"), lambda value: 100 * (1 - value / 100))
    component_weights = {key: w.get(key, DEFAULT_WEIGHTS[key]) for key in DEFAULT_WEIGHTS}
    total_w = sum(component_weights.values()) or 1
    total = _clamp(
        (aqi * component_weights["aqi"] + fog * component_weights["fog"] + rain * component_weights["rain"])
        / total_w
    )
    return {"total": total, "aqi": aqi, "fog": fog, "rain": rain, "basis": basis}


def passes_strict(listing: dict, c: dict, stay_type: str) -> bool:
    max_price = c.get("max_rent_inr")
    price = price_for_stay_type(listing, stay_type)
    if max_price is not None and (price is None or price > max_price):
        return False
    min_bhk = c.get("min_bhk")
    if min_bhk is not None and (listing.get("bhk") is None or listing["bhk"] < min_bhk):
        return False
    if c.get("furnished_required") and listing.get("is_furnished") is not True:
        return False
    for place in places.NEARBY_KM:
        max_km, km = c.get(f"max_{place}_km"), places.km_to(listing, place)
        if max_km is not None and (km is None or km > max_km):
            return False
    if c.get("max_area_km") is not None:
        km = areas.km_from(listing, c.get("near_locality"))
        if km is None or km > c["max_area_km"]:
            return False
    return True


def match_score(listing: dict, ws: dict, c: dict, stay_type: str) -> int:
    """Winter, budget, area, hospital, station and park all count the same way: each one the user
    did not mention gets a small fixed share, and the ones they did mention split the rest equally.
    Budget and area only take part when mentioned: without one there is nothing to compare with."""
    parts = {"winter": ws["total"], **{place: places.score(listing, place) for place in places.NEARBY_KM}}
    mentioned = set(c.get("wanted_places") or [])
    if c.get("weather_mentioned"):
        mentioned.add("winter")
    max_price = c.get("max_rent_inr")
    if max_price is not None and max_price > 0:
        price = price_for_stay_type(listing, stay_type)
        # Within budget is within budget: cheaper homes don't score higher.
        parts["budget"] = 100 if price is not None and price <= max_price else 0
        mentioned.add("budget")
    area_km = areas.km_from(listing, c.get("near_locality"))
    if area_km is not None:
        parts["area"] = areas.score(area_km)
        mentioned.add("area")
    if not mentioned:
        return _clamp(sum(parts.values()) / len(parts))
    each = (1 - UNMENTIONED_SHARE * (len(parts) - len(mentioned))) / len(mentioned)
    return _clamp(sum(value * (each if name in mentioned else UNMENTIONED_SHARE) for name, value in parts.items()))


def rank(listings: list[dict], constraints: dict, stay_type: str) -> list[dict]:
    out = []
    for listing in listings:
        if not passes_strict(listing, constraints, stay_type):
            continue
        ws = winter_score(listing, stay_type, constraints.get("weights"))
        out.append({
            "listing": listing,
            "price_inr": price_for_stay_type(listing, stay_type),
            "winter_score": ws,
            "match_score": match_score(listing, ws, constraints, stay_type),
            "area_km": areas.km_from(listing, constraints.get("near_locality")),
            "tradeoff_summary": "",
        })
    # Best winter first; the site can also sort by match.
    out.sort(key=lambda r: (-r["winter_score"]["total"], -r["match_score"]))
    return out
