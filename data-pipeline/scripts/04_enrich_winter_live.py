"""Step 4: what this winter looks like right now (Open-Meteo, free, no key). Re-run daily.

Reads  data/processed/03_historical.json
Writes data/processed/04_live.json  (+ winter_live)

Per listing (lat/lng rounded to 2 decimals so nearby flats share requests):
  * Air Quality API  current=us_aqi,pm2_5; hourly pm2_5 with past_days=30, forecast_days=7
  * Forecast API     hourly weather_code, visibility with past_days=30, forecast_days=16,
                     models=best_match,icon_seamless (both in one request)

Fog day = at least 3 hours between 00:00 and 10:00 IST flagged as fog, matching step 3:
  * days ICON covers (all past days, ~8 forecast days): ICON weather_code 45/48
  * later forecast days ICON doesn't reach: default model, weather_code 45/48 or visibility < 1 km
Null values (hours a model doesn't cover) are skipped, never counted as 0.

Responses are cached per calendar day (data/cache/), so same-day re-runs are free.

Usage:  python scripts/04_enrich_winter_live.py [--no-cache]
"""
from __future__ import annotations

import argparse
import datetime as dt
from collections import defaultdict

from common import CITIES, PROCESSED_DIR, TIMEZONE, cached_get, describe, mean, read_json, write_json

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WX_URL = "https://api.open-meteo.com/v1/forecast"
FOG_CODES = {45, 48}
FOG_HOURS = range(0, 11)
FOG_MIN_HOURS = 3
FOG_VISIBILITY_M = 1000
BATCH = 20  # points per request: same API cost, far fewer slow round-trips


def fog_hours_by_day(times, codes, vis=None) -> dict[str, int | None]:
    """{date: fog hours in 00-10h}, or None for a date where the model has no data at all."""
    has_data, hours = defaultdict(bool), defaultdict(int)
    vis = vis or [None] * len(times)
    for t, c, v in zip(times, codes, vis):
        day = t[:10]
        if c is None and v is None:
            continue
        has_data[day] = True
        if int(t[11:13]) not in FOG_HOURS:
            continue
        if (c is not None and int(c) in FOG_CODES) or (v is not None and v < FOG_VISIBILITY_M):
            hours[day] += 1
    days = sorted({t[:10] for t in times})
    return {d: (hours[d] if has_data[d] else None) for d in days}


def fetch_batch(points: list[tuple[float, float]], tag: str, use_cache: bool) -> list[tuple[dict, dict]]:
    """One AQ + one forecast request for up to BATCH points (Open-Meteo accepts coordinate lists)."""
    coords = {"latitude": ",".join(str(p[0]) for p in points),
              "longitude": ",".join(str(p[1]) for p in points), "timezone": TIMEZONE}
    aq = cached_get(AQ_URL, {**coords, "current": "us_aqi,pm2_5", "hourly": "pm2_5",
                             "past_days": 30, "forecast_days": 7}, cache_tag=tag, use_cache=use_cache)
    wx = cached_get(WX_URL, {**coords, "hourly": "weather_code,visibility", "past_days": 30,
                             "forecast_days": 16, "models": "best_match,icon_seamless"},
                    cache_tag=tag, use_cache=use_cache)
    aq, wx = (aq if isinstance(aq, list) else [aq]), (wx if isinstance(wx, list) else [wx])
    return list(zip(aq, wx))


def summarize(aq: dict, wx: dict) -> dict:
    now = aq["current"]["time"]  # local time, e.g. 2026-12-18T20:30
    hours = list(zip(aq["hourly"]["time"], aq["hourly"]["pm2_5"]))
    past_pm = [v for t, v in hours if t < now]
    next_pm = [v for t, v in hours if t >= now[:13]]

    h = wx["hourly"]
    icon = fog_hours_by_day(h["time"], h["weather_code_icon_seamless"])  # ICON: weather code only
    best = fog_hours_by_day(h["time"], h["weather_code_best_match"], h["visibility_best_match"])
    today = now[:10]
    past_fog = [icon[d] for d in icon if d < today]
    fut_fog = [icon[d] if icon[d] is not None else best.get(d) for d in icon if d >= today]

    def count(days):
        known = [x for x in days if x is not None]
        return sum(1 for x in known if x >= FOG_MIN_HOURS) if known else None

    def rnd(v):
        return None if v is None else int(round(v))

    return {
        "as_of": now,
        "current_aqi": rnd(aq["current"].get("us_aqi")),
        "current_pm25": rnd(aq["current"].get("pm2_5")),
        "past_30d_avg_pm25": rnd(mean(past_pm)),
        "forecast_7d_avg_pm25": rnd(mean(next_pm)),
        "past_30d_fog_days": count(past_fog),
        "forecast_16d_fog_days": count(fut_fog),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-cache", action="store_true", help="re-fetch even if fetched earlier today")
    args = ap.parse_args()

    listings = read_json(PROCESSED_DIR / "03_historical.json")
    tag = dt.date.today().isoformat()
    points = sorted({(round(x["lat"], 2), round(x["lng"], 2)) for x in listings})
    print(f"{len(listings)} listings -> {len(points)} rounded points in batches of {BATCH} (cached for {tag})")

    live = {}
    for start in range(0, len(points), BATCH):
        chunk = points[start:start + BATCH]
        for point, (aq, wx) in zip(chunk, fetch_batch(chunk, tag, not args.no_cache)):
            live[point] = summarize(aq, wx)
        print(f"  {start + len(chunk)}/{len(points)} points done")

    for item in listings:
        item["winter_live"] = live[(round(item["lat"], 2), round(item["lng"], 2))]

    print("\nPer-city summary across listings:")
    for city in CITIES:
        ls = [x["winter_live"] for x in listings if x["city"] == city]
        print(f" {city} (as of {ls[0]['as_of']})")
        for k in ("current_aqi", "current_pm25", "past_30d_avg_pm25", "forecast_7d_avg_pm25",
                  "past_30d_fog_days", "forecast_16d_fog_days"):
            print(describe(k, [x[k] for x in ls]))
        missing = sum(1 for x in ls for v in x.values() if v is None)
        if missing:
            print(f"  ({missing} null values: the API had no data for those fields)")

    write_json(PROCESSED_DIR / "04_live.json", listings)


if __name__ == "__main__":
    main()
