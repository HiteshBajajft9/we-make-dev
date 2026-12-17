"""Strict filtering + soft scoring. Formulas documented in API_CONTRACT.md."""
from __future__ import annotations

DEFAULT_WEIGHTS = {"aqi": 0.5, "fog": 0.3, "rain": 0.2}


def _clamp(x: float) -> int:
    return int(round(max(0.0, min(100.0, x))))


def rent_for_mode(listing: dict, mode: str) -> int:
    return listing["short_term_rent_inr"] if mode == "short_term" else listing["monthly_rent_inr"]


def winter_score(listing: dict, mode: str, weights: dict | None = None) -> dict:
    w = weights or DEFAULT_WEIGHTS
    hist, live = listing["winter_historical"], listing["winter_live"]
    if mode == "short_term":
        pm25 = live.get("forecast_14d_avg_pm25") or hist["avg_pm25"]
        fog = _clamp(100 * (1 - live.get("forecast_14d_fog_days", 0) / 10))
        basis = "live_14d"
    else:
        pm25 = hist["avg_pm25"]
        fog = _clamp(100 * (1 - hist["fog_days_per_winter"] / 40))
        basis = "historical_3yr"
    aqi = _clamp(100 * (1 - (pm25 - 15) / 235))
    rain = _clamp(100 * (1 - hist["avg_winter_rain_mm"] / 100))
    total_w = sum(w.values()) or 1
    total = _clamp((aqi * w["aqi"] + fog * w["fog"] + rain * w["rain"]) / total_w)
    return {"total": total, "aqi": aqi, "fog": fog, "rain": rain, "basis": basis}


def passes_strict(listing: dict, c: dict, mode: str) -> bool:
    if c.get("max_rent_inr") and rent_for_mode(listing, mode) > c["max_rent_inr"]:
        return False
    if c.get("min_bhk") and listing["bhk"] < c["min_bhk"]:
        return False
    if c.get("furnished_required") and not listing["is_furnished"]:
        return False
    if c.get("max_hospital_km") and listing["nearest_hospital_km"] > c["max_hospital_km"]:
        return False
    return True


def match_score(listing: dict, ws: dict, c: dict, mode: str) -> int:
    rent = rent_for_mode(listing, mode)
    budget_fit = _clamp(100 * (1.5 - rent / c["max_rent_inr"])) if c.get("max_rent_inr") else 50
    hospital = _clamp(100 * (1 - listing["nearest_hospital_km"] / 10))
    score = 0.6 * ws["total"] + 0.2 * budget_fit + 0.2 * hospital
    near = (c.get("near_locality") or "").lower()
    if near and any(tok in f"{listing['title']} {listing['locality']}".lower() for tok in near.split() if len(tok) > 3):
        score += 8  # small bonus for matching the requested area
    return _clamp(score)


def rank(listings: list[dict], constraints: dict, mode: str, limit: int = 10) -> list[dict]:
    out = []
    for listing in listings:
        if not passes_strict(listing, constraints, mode):
            continue
        ws = winter_score(listing, mode, constraints.get("weights"))
        out.append({
            "listing": listing,
            "rent_for_mode_inr": rent_for_mode(listing, mode),
            "winter_score": ws,
            "match_score": match_score(listing, ws, constraints, mode),
            "tradeoff_summary": "",
        })
    out.sort(key=lambda r: r["match_score"], reverse=True)
    return out[:limit]
