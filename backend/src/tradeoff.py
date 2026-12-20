"""1-line AI trade-off summary per ranked result (Bedrock, with a template fallback)."""
from __future__ import annotations

import logging

import config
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
    return f"₹{price:,.0f}/month"


def _poi_details(listing: dict) -> list[str]:
    nearby = listing.get("nearby_pois") or {}
    details = []
    for kind in ("station", "park"):
        poi = nearby.get(kind) or {}
        name = poi.get("nearest_name")
        if not name:
            continue
        distance = poi.get("nearest_km")
        details.append(f"{kind} {name}" if distance is None else f"{kind} {name} ({distance} km)")
    return details


def _facts(r: dict, stay_type: str) -> dict:
    l = r["listing"]
    stay_type = _stay_type(stay_type)
    short = stay_type == "1_month"
    live = l.get("winter_live") or {}
    historical = l.get("winter_historical") or {}
    if short:
        pm_values = [
            value for value in (live.get("forecast_7d_avg_pm25"), live.get("past_30d_avg_pm25"))
            if value is not None
        ]
        pm25 = sum(pm_values) / len(pm_values) if pm_values else None
        fog_days = live.get("forecast_16d_fog_days")
        fog_period = "in the next 16 days"
    else:
        pm25 = historical.get("avg_pm25")
        fog_days = historical.get("fog_days_per_winter")
        fog_period = "per winter"
    hospital_km = l.get("nearest_hospital_km")
    hospital_name = l.get("nearest_hospital_name")
    hospital = None
    if hospital_name:
        hospital = f"{hospital_km} km to {hospital_name}" if hospital_km is not None else hospital_name
    return {
        "listing_id": l["listing_id"],
        "title": l["title"],
        "price": _format_price(r.get("price_inr"), stay_type),
        "pm25": pm25,
        "air_quality": None if pm25 is None else _air_label(pm25),
        "fog_days": fog_days,
        "fog_period": fog_period,
        "hospital": hospital,
        "nearby_pois": _poi_details(l),
        "winter_score": r["winter_score"]["total"],
    }


def template_summary(r: dict, stay_type: str) -> str:
    f = _facts(r, stay_type)
    details = [f["price"]]
    if f["hospital"]:
        details.append(f["hospital"])
    details.extend(f["nearby_pois"])
    if f["pm25"] is None:
        air = "air data unavailable"
    else:
        air = f"air is {_air_label(f['pm25'])} (PM2.5 ~{f['pm25']:g})"
    if f["fog_days"] is None:
        fog = "fog data unavailable"
    else:
        fog = f"~{f['fog_days']} fog days {f['fog_period']}"
    return f"{'; '.join(details)}; {air}; {fog}."


def add_summaries(results: list[dict], constraints: dict, stay_type: str) -> None:
    if config.LLM_PROVIDER == "bedrock" and results:
        try:
            import llm

            out = llm.call_json(TRADEOFF_SYSTEM,
                                {"stay_type": stay_type, "user_constraints": constraints,
                                 "ranked_flats": [_facts(r, stay_type) for r in results]},
                                TRADEOFF_SCHEMA, max_tokens=800)
            by_id = {s["listing_id"]: s["summary"] for s in out["summaries"]}
            for r in results:
                r["tradeoff_summary"] = by_id.get(r["listing"]["listing_id"]) or template_summary(r, stay_type)
            return
        except Exception:
            log.exception("LLM trade-off failed; using templates")
    for r in results:
        r["tradeoff_summary"] = template_summary(r, stay_type)
