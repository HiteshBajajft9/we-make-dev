"""Step 3: what winters are usually like at each listing (Open-Meteo, free, no key).

Reads  data/processed/02_pois.json
Writes data/processed/03_historical.json  (+ winter_historical)

Uses 3 completed winters (Nov-Feb):
  2023-11-01..2024-02-29, 2024-11-01..2025-02-28, 2025-11-01..2026-02-28
  * Air Quality API          hourly pm2_5, us_aqi
  * Historical Forecast API, default model: daily rain_sum (+ hourly visibility, logged only)
  * Historical Forecast API, DWD ICON model (models=icon_seamless): hourly weather_code

A "fog day" = at least FOG_MIN_HOURS hours between 00:00 and 10:00 IST where ICON reports
weather_code 45/48 (fog / rime fog).

Why ICON for fog: the default model's archive reports ~0 fog days in Gurgaon for 2023-24 and
2024-25 (a known-foggy period) and only starts reporting fog from 2025-26, so its fog data is
inconsistent across years. ICON reports fog codes consistently in all three winters. ICON's
"rain" undercounts (it leaves out showers), so rain still comes from the default model.

Listings are snapped to a 0.1 degree grid (~11 km) for these calls. The weather models are
~9-25 km and the air-quality model ~45 km, so a finer grid returns the same numbers while
multiplying the requests (each 4-month request counts as ~9 calls against Open-Meteo's
free fair-use limit). All responses are cached in data/cache/.

Usage:  python scripts/03_enrich_winter_historical.py
"""
from __future__ import annotations

from collections import defaultdict

from common import CITIES, PROCESSED_DIR, TIMEZONE, cached_get, describe, mean, read_json, snap, write_json

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WX_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
WINTERS = [("2023-11-01", "2024-02-29"), ("2024-11-01", "2025-02-28"), ("2025-11-01", "2026-02-28")]
GRID_DEG = 0.1
FOG_CODES = {45, 48}
FOG_HOURS = range(0, 11)  # 00:00-10:00 local
FOG_MIN_HOURS = 3         # >= 3 foggy morning hours; 1 also counts brief mist
FOG_MODEL = "icon_seamless"


def fog_days(times: list[str], codes: list, min_hours: int = FOG_MIN_HOURS) -> int:
    """Days with >= min_hours fog-coded hours in the 00-10h window. Null hours are skipped."""
    hours = defaultdict(int)
    for t, c in zip(times, codes):
        if c is not None and int(t[11:13]) in FOG_HOURS and int(c) in FOG_CODES:
            hours[t[:10]] += 1
    return sum(1 for n in hours.values() if n >= min_hours)


def low_vis_days(times: list[str], vis: list, threshold_m: float) -> int:
    """Logged only, to compare against the ICON fog count."""
    return len({t[:10] for t, v in zip(times, vis) if v is not None and int(t[11:13]) in FOG_HOURS and v < threshold_m})


def winter_stats(lat: float, lng: float, start: str, end: str) -> dict:
    base = {"latitude": lat, "longitude": lng, "start_date": start, "end_date": end, "timezone": TIMEZONE}
    aq = cached_get(AQ_URL, {**base, "hourly": "pm2_5,us_aqi"})["hourly"]
    wx = cached_get(WX_URL, {**base, "hourly": "weather_code,visibility", "daily": "rain_sum"})
    icon = cached_get(WX_URL, {**base, "hourly": "weather_code,visibility", "daily": "rain_sum", "models": FOG_MODEL})
    hourly, ih = wx["hourly"], icon["hourly"]
    vis = hourly.get("visibility") or [None] * len(hourly["time"])
    icon_codes = ih.get("weather_code") or [None] * len(ih["time"])
    rain = [r for r in wx["daily"].get("rain_sum", []) if r is not None]
    return {
        "pm25": mean(aq["pm2_5"]),
        "aqi": mean(aq["us_aqi"]),
        "fog": fog_days(ih["time"], icon_codes) if any(c is not None for c in icon_codes) else None,
        "fog_1h": fog_days(ih["time"], icon_codes, 1),
        "vis_lt_1000": low_vis_days(hourly["time"], vis, 1000),
        "rain_mm": sum(rain) if rain else None,
    }


def main() -> None:
    listings = read_json(PROCESSED_DIR / "02_pois.json")
    cells = sorted({snap(x["lat"], x["lng"], GRID_DEG) for x in listings})
    print(f"{len(listings)} listings -> {len(cells)} grid cells x {len(WINTERS)} winters x 3 requests "
          f"= {len(cells) * len(WINTERS) * 2} requests (cached ones are free)")

    per_cell = {}
    for i, (lat, lng) in enumerate(cells, 1):
        winters = [winter_stats(lat, lng, s, e) for s, e in WINTERS]
        per_cell[(lat, lng)] = winters
        print(f"  [{i}/{len(cells)}] {lat},{lng}: pm25 {[round(w['pm25'] or 0) for w in winters]} "
              f"fog {[w['fog'] for w in winters]} rain {[round(w['rain_mm'] or 0) for w in winters]}")

    def r(v, nd=0):
        return None if v is None else (int(round(v)) if nd == 0 else round(v, nd))

    for item in listings:
        ws = per_cell[snap(item["lat"], item["lng"], GRID_DEG)]
        item["winter_historical"] = {
            "avg_pm25": r(mean(w["pm25"] for w in ws)),
            "avg_aqi": r(mean(w["aqi"] for w in ws)),
            "fog_days_per_winter": r(mean(w["fog"] for w in ws), 1),
            "avg_winter_rain_mm": r(mean(w["rain_mm"] for w in ws), 1),
        }

    # Sanity report: do Gurgaon vs Mumbai look realistic?
    print("\nPer-city summary across listings (3-winter averages):")
    for city in CITIES:
        hs = [x["winter_historical"] for x in listings if x["city"] == city]
        print(f" {city}")
        for k in ("avg_pm25", "avg_aqi", "fog_days_per_winter", "avg_winter_rain_mm"):
            print(describe(k, [h[k] for h in hs]))
        city_cells = {snap(x["lat"], x["lng"], GRID_DEG) for x in listings if x["city"] == city}
        agg = defaultdict(list)
        for c in city_cells:
            for idx, w in enumerate(per_cell[c]):
                y = f"{WINTERS[idx][0][:4]}-{WINTERS[idx][1][2:4]}"
                agg[f"{y} fog days (>=1h)"].append(w["fog_1h"])
                agg[f"{y} fog days (>=3h, used)"].append(w["fog"])
                agg[f"{y} default-model vis<1km"].append(w["vis_lt_1000"])
                agg[f"{y} rain mm"].append(w["rain_mm"])
                agg[f"{y} pm25"].append(w["pm25"])
        for k in sorted(agg):
            print(describe(k, agg[k]))

    write_json(PROCESSED_DIR / "03_historical.json", listings)


if __name__ == "__main__":
    main()
