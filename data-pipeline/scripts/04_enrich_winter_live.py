"""Step 4: add winter_live from Open-Meteo forecasts. Re-run this daily before demos.

  current_aqi            current US AQI (Air Quality API)
  forecast_14d_avg_pm25  mean forecast PM2.5. NOTE: the Air Quality API only forecasts ~5-7 days,
                         so this averages every forecast hour it returns (field name kept per contract).
  forecast_14d_fog_days  days in the next 14 with min visibility < 1000 m (Forecast API)

Usage: python scripts/04_enrich_winter_live.py [--no-cache]
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from statistics import mean

import common
from common import PROCESSED_DIR, cached_get, grid_key, read_json, write_json

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TZ = "Asia/Kolkata"


def live_stats(lat: float, lng: float) -> dict:
    aq = cached_get(AQ_URL, {"latitude": lat, "longitude": lng, "hourly": "pm2_5",
                             "current": "us_aqi", "forecast_days": 7, "timezone": TZ})
    pm25 = [v for v in aq["hourly"]["pm2_5"] if v is not None]

    fc = cached_get(FORECAST_URL, {"latitude": lat, "longitude": lng, "hourly": "visibility",
                                   "forecast_days": 14, "timezone": TZ})
    min_vis = defaultdict(lambda: float("inf"))
    for ts, vis in zip(fc["hourly"]["time"], fc["hourly"]["visibility"]):
        if vis is not None:
            min_vis[ts[:10]] = min(min_vis[ts[:10]], vis)

    return {
        "current_aqi": aq.get("current", {}).get("us_aqi"),
        "forecast_14d_avg_pm25": round(mean(pm25)) if pm25 else None,
        "forecast_14d_fog_days": sum(1 for v in min_vis.values() if v < 1000),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(PROCESSED_DIR / "03_historical.json"))
    ap.add_argument("--output", default=str(PROCESSED_DIR / "listings.json"))
    ap.add_argument("--no-cache", action="store_true", help="force fresh forecasts")
    args = ap.parse_args()

    if args.no_cache:
        common.CACHE_DIR = common.CACHE_DIR / "live-tmp"
        common.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        for f in common.CACHE_DIR.glob("*.json"):
            f.unlink()

    listings = read_json(args.input)
    cells = defaultdict(list)
    for item in listings:
        cells[grid_key(item["lat"], item["lng"])].append(item)
    for (lat, lng), items in cells.items():
        stats = live_stats(lat, lng)
        for item in items:
            item["winter_live"] = stats
    write_json(args.output, listings)


if __name__ == "__main__":
    main()
