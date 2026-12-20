"""1-line AI trade-off summary per ranked result (Bedrock, with a template fallback)."""
from __future__ import annotations

import logging
import re

import config
import places
from prompts import TRADEOFF_SCHEMA, TRADEOFF_SYSTEM

log = logging.getLogger(__name__)


def _air_label(pm25: float | None) -> str:
    if pm25 is None:
        return "unavailable"
    if pm25 <= 35:
        return "good"
    if pm25 <= 60:
        return "moderate"
    if pm25 <= 120:
        return "poor"
    return "very poor"


def _stay_type(value: str) -> str:
    return "1_month" if value == "short_term" else value


def _format_amount(value: int | float, divisor: int, unit: str) -> str:
    amount = f"{value / divisor:.2f}".rstrip("0").rstrip(".")
    return f"₹{amount} {unit}"


def _format_price(price: int | float | None, stay_type: str) -> str:
    if price is None:
        return "Price unavailable"
    if stay_type == "buy":
        if price >= 10_000_000:
            return _format_amount(price, 10_000_000, "crore")
        return _format_amount(price, 100_000, "lakh")
    digits = f"{price:.0f}"
    if len(digits) > 3:  # Indian commas: 1,25,000
        digits = re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", digits[:-3]) + "," + digits[-3:]
    return f"₹{digits}/month"


def _facts(r: dict, c: dict, stay_type: str) -> dict:
    """What the summary may talk about: the price and whatever the user mentioned.
    If they mentioned nothing, the air and the nearest hospital, station and park."""
    l = r["listing"]
    short = _stay_type(stay_type) == "1_month"
    live = l.get("winter_live") or {}
    historical = l.get("winter_historical") or {}
    wanted, weather = c.get("wanted_places") or [], c.get("weather_mentioned") or []
    if not (wanted or weather or r.get("area_km") is not None):
        wanted, weather = list(places.NEARBY_KM), ["air"]

    facts = {"listing_id": l["listing_id"], "price": _format_price(r.get("price_inr"), stay_type)}
    if r.get("area_km") is not None:
        facts["distance_from_area"] = f"{r['area_km']:g} km from {c['near_locality']}"
    for place in wanted:
        poi = (l.get("nearby_pois") or {}).get(place) or {}
        if poi.get("nearest_name") and poi.get("nearest_km") is not None:
            name = "a park" if poi["nearest_name"] == "Unnamed Park" else poi["nearest_name"]
            facts[place] = f"{poi['nearest_km']:g} km to {name}"
    if "air" in weather:
        values = [live.get("forecast_7d_avg_pm25"), live.get("past_30d_avg_pm25")] if short else [historical.get("avg_pm25")]
        values = [value for value in values if value is not None]
        facts["air"] = (f"air is {_air_label(sum(values) / len(values))} (PM2.5 ~{sum(values) / len(values):g})"
                        if values else "air data unavailable")
    if "fog" in weather:
        days = live.get("forecast_16d_fog_days") if short else historical.get("fog_days_per_winter")
        facts["fog"] = ("fog data unavailable" if days is None
                        else f"~{days:g} fog days {'in the next 16 days' if short else 'per winter'}")
    if "rain" in weather:
        rain = historical.get("avg_winter_rain_mm")
        facts["rain"] = "rain data unavailable" if rain is None else f"~{rain:g} mm of rain per winter"
    return facts


def template_summary(r: dict, constraints: dict, stay_type: str) -> str:
    facts = _facts(r, constraints, stay_type)
    return "; ".join(value for key, value in facts.items() if key != "listing_id") + "."


def add_summaries(results: list[dict], constraints: dict, stay_type: str) -> None:
    for r in results:
        r["tradeoff_summary"] = template_summary(r, constraints, stay_type)
    if config.LLM_PROVIDER != "bedrock" or not results:
        return
    # The AI writes the homes at the top of either sort order; the rest keep the template.
    by_match = sorted(results, key=lambda r: -r["match_score"])
    top = {r["listing"]["listing_id"]: r for r in results[:config.AI_SUMMARY_COUNT] + by_match[:config.AI_SUMMARY_COUNT]}
    try:
        import llm

        out = llm.call_json(TRADEOFF_SYSTEM,
                            {"stay_type": stay_type, "flats": [_facts(r, constraints, stay_type) for r in top.values()]},
                            TRADEOFF_SCHEMA, max_tokens=1200)
        for s in out["summaries"]:
            if s["listing_id"] in top and s["summary"].strip():
                top[s["listing_id"]]["tradeoff_summary"] = s["summary"].strip()
    except Exception:
        log.exception("LLM trade-off failed; using templates")
