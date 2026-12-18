"""1-line AI trade-off summary per ranked result (Bedrock, with a template fallback)."""
from __future__ import annotations

import logging

import config
from prompts import TRADEOFF_SCHEMA, TRADEOFF_SYSTEM

log = logging.getLogger(__name__)


def _air_label(pm25: float) -> str:
    if pm25 <= 35:
        return "good"
    if pm25 <= 60:
        return "moderate"
    if pm25 <= 120:
        return "poor"
    return "very poor"


def _facts(r: dict, mode: str) -> dict:
    l = r["listing"]
    short = mode == "short_term"
    return {
        "listing_id": l["listing_id"],
        "title": l["title"],
        "rent_inr": r["rent_for_mode_inr"],
        "pm25": l["winter_live"]["forecast_14d_avg_pm25"] if short else l["winter_historical"]["avg_pm25"],
        "fog_days": l["winter_live"]["forecast_14d_fog_days"] if short else l["winter_historical"]["fog_days_per_winter"],
        "fog_period": "in the next 2 weeks" if short else "per winter",
        "hospital": f"{l['nearest_hospital_km']} km to {l['nearest_hospital_name']}",
        "winter_score": r["winter_score"]["total"],
    }


def template_summary(r: dict, mode: str) -> str:
    f = _facts(r, mode)
    return (f"₹{f['rent_inr']:,}/mo, {f['hospital']}; air is {_air_label(f['pm25'])} "
            f"(PM2.5 ~{f['pm25']}) with ~{f['fog_days']} fog days {f['fog_period']}.")


def add_summaries(results: list[dict], constraints: dict, mode: str) -> None:
    if config.LLM_PROVIDER == "bedrock" and results:
        try:
            import llm

            out = llm.call_json(TRADEOFF_SYSTEM,
                                {"mode": mode, "user_constraints": constraints,
                                 "ranked_flats": [_facts(r, mode) for r in results]},
                                TRADEOFF_SCHEMA, max_tokens=800)
            by_id = {s["listing_id"]: s["summary"] for s in out["summaries"]}
            for r in results:
                r["tradeoff_summary"] = by_id.get(r["listing"]["listing_id"]) or template_summary(r, mode)
            return
        except Exception:
            log.exception("Bedrock trade-off failed; using templates")
    for r in results:
        r["tradeoff_summary"] = template_summary(r, mode)
