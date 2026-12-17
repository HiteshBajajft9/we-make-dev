"""Step 3: add winter_historical (3 winters, Nov–Feb) from Open-Meteo. No API key needed.

  avg_pm25            mean hourly PM2.5 (Air Quality API, CAMS)
  avg_aqi             mean hourly US AQI (Air Quality API)  -- note: US AQI, not Indian NAQI
  fog_days_per_winter days with a fog signal 00–10h local, averaged per winter (Historical Weather API)
                      fog signal = weather_code 45/48, or RH >= 95% & wind <= 8 km/h & temp-dewpoint <= 1°C
  avg_winter_rain_mm  total Nov–Feb precipitation, averaged per winter

Listings are snapped to a ~11 km grid so nearby flats share one API call.
Usage: python scripts/03_enrich_winter_historical.py
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from statistics import mean

from common import PROCESSED_DIR, cached_get, grid_key, read_json, write_json

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
WINTERS = [("2023-11-01", "2024-02-29"), ("2024-11-01", "2025-02-28"), ("2025-11-01", "2026-02-28")]
TZ = "Asia/Kolkata"


def winter_stats(lat: float, lng: float) -> dict:
    pm25, aqi, fog_days, rain = [], [], [], []
    for start, end in WINTERS:
        aq = cached_get(AQ_URL, {"latitude": lat, "longitude": lng, "hourly": "pm2_5,us_aqi",
                                 "start_date": start, "end_date": end, "timezone": TZ})
        pm25 += [v for v in aq["hourly"]["pm2_5"] if v is not None]
        aqi += [v for v in aq["hourly"]["us_aqi"] if v is not None]

        wx = cached_get(ARCHIVE_URL, {
            "latitude": lat, "longitude": lng, "start_date": start, "end_date": end, "timezone": TZ,
            "hourly": "temperature_2m,dew_point_2m,relative_humidity_2m,wind_speed_10m,weather_code",
            "daily": "precipitation_sum",
        })
        h = wx["hourly"]
        foggy = set()
        for i, ts in enumerate(h["time"]):
            if int(ts[11:13]) > 10:
                continue
            code, rh, wind = h["weather_code"][i], h["relative_humidity_2m"][i], h["wind_speed_10m"][i]
            t, td = h["temperature_2m"][i], h["dew_point_2m"][i]
            if code in (45, 48) or (None not in (rh, wind, t, td) and rh >= 95 and wind <= 8 and t - td <= 1):
                foggy.add(ts[:10])
        fog_days.append(len(foggy))
        rain.append(sum(v for v in wx["daily"]["precipitation_sum"] if v is not None))

    return {
        "avg_pm25": round(mean(pm25)) if pm25 else None,
        "avg_aqi": round(mean(aqi)) if aqi else None,
        "fog_days_per_winter": round(mean(fog_days)),
        "avg_winter_rain_mm": round(mean(rain)),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(PROCESSED_DIR / "02_hospitals.json"))
    ap.add_argument("--output", default=str(PROCESSED_DIR / "03_historical.json"))
    args = ap.parse_args()

    listings = read_json(args.input)
    cells = defaultdict(list)
    for item in listings:
        cells[grid_key(item["lat"], item["lng"])].append(item)
    print(f"{len(listings)} listings -> {len(cells)} grid cells")

    for i, ((lat, lng), items) in enumerate(cells.items(), 1):
        print(f"  [{i}/{len(cells)}] {lat},{lng}")
        stats = winter_stats(lat, lng)
        for item in items:
            item["winter_historical"] = stats
    write_json(args.output, listings)


if __name__ == "__main__":
    main()
