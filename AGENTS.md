# AGENTS.md — AI Coding Agent Instructions

Read this entire file before generating or modifying code. This is a 4-day hackathon project (WeMakeDevs × AWS Winter Hacks). Prioritize **working, clean, demo-ready MVP code** over over-engineering.

---

## 1. Hard Constraints
* **Zero Paid APIs:** Never introduce Google Maps API, Mapbox paid tiers, or paid real estate APIs.
* **Approved Free External APIs:**
  * **Weather & AQI:** Open-Meteo (Air Quality API, Forecast API, Historical Forecast API, Historical Weather API) — no API key required.
  * **Hospitals / POIs:** OpenStreetMap Overpass API — no API key required.
  * **Maps:** Leaflet + OpenStreetMap tiles.
  * **LLM fallback:** Gemini API free tier, used only when Amazon Bedrock fails. Bedrock stays the primary LLM.
* **Mandatory AWS Stack:** DynamoDB, Lambda, API Gateway, Amazon Bedrock (or AWS Strands Agents), S3 (if needed), Amplify.
* **Never Call Overpass Live Per User Request:** Overpass is rate-limited. All hospital distances and historical Open-Meteo winter scores MUST be pre-computed in `/data-pipeline` and stored in DynamoDB.

---

## 2. Repository Structure & Ownership
Keep changes strictly within your assigned directory to prevent merge conflicts across 3 developers:
* `/data-pipeline` — Scripts to clean Kaggle CSV, fetch Open-Meteo + Overpass data, and seed DynamoDB.
* `/backend` — AWS Lambda handlers, LLM prompts, constraint parser, and scoring engine.
* `/frontend` — Web app (React/Vite/Tailwind + Leaflet), deployed via AWS Amplify.

---

## 3. Data Contracts (DO NOT BREAK WITHOUT TEAM AGREEMENT)

### A. DynamoDB Table: `WinterListings`
* **Partition Key:** `city` (String): `"Gurgaon"` or `"Mumbai"`. Mumbai includes Thane and Navi Mumbai; the zone goes in `locality`.
* **Sort Key:** `listing_id` (String): `gur_001`… / `mum_001`…
* **Source:** 99acres listings (Kaggle) for Gurgaon + Mumbai, 50 per city (25 rent, 25 buy). Built by `/data-pipeline`; the committed output is `data-pipeline/data/processed/enriched_listings.json`.
* **Attributes** (every key is always present; `null` = not applicable):
```json
{
  "city": "Gurgaon",
  "listing_id": "gur_002",
  "source_id": "X71531970",
  "listing_type": "rent",
  "stay_types": ["1_month", "long_term"],
  "title": "2BHK Semi-furnished Flat in DLF Phase 4",
  "locality": "DLF Phase 4, Gurgaon",
  "lat": 28.460056,
  "lng": 77.089036,
  "property_type": "Residential Apartment",
  "bhk": 2,
  "area_sqft": 1105,
  "furnishing": "semi_furnished",
  "is_furnished": false,
  "monthly_rent_inr": 50000,
  "short_term_eligible": true,
  "short_term_rent_inr": 62500,
  "sale_price_inr": null,
  "nearest_hospital_km": 0.6,
  "nearest_hospital_name": "SCI Hospital",
  "nearby_pois": {
    "hospital": { "nearest_name": "SCI Hospital", "nearest_km": 0.6, "count_2km": 11 },
    "station": { "nearest_name": "Sector 42-43", "nearest_km": 0.83, "count_2km": 5 },
    "park": { "nearest_name": "Warizabad Ecorestoration Park", "nearest_km": 0.53, "count_2km": 51 }
  },
  "winter_historical": {
    "avg_pm25": 107,
    "avg_aqi": 189,
    "fog_days_per_winter": 37.0,
    "avg_winter_rain_mm": 40.9
  },
  "winter_live": {
    "as_of": "2026-12-18T21:30",
    "current_aqi": 167,
    "current_pm25": 102,
    "past_30d_avg_pm25": 127,
    "forecast_7d_avg_pm25": 112,
    "past_30d_fog_days": 6,
    "forecast_16d_fog_days": 2
  }
}
```

### B. Field rules
| Field | Rule |
|---|---|
| `listing_type` | `"rent"` or `"buy"`. |
| `stay_types` | Search modes the listing appears in: `"1_month"`, `"long_term"`, `"buy"`. Rent + `short_term_eligible` → `["1_month","long_term"]`; other rent → `["long_term"]`; buy → `["buy"]`. |
| `monthly_rent_inr` | Rent only (99acres asking rent). `null` for buy. |
| `short_term_eligible` | `true` only for rent that is furnished **or** semi-furnished **and** studio / 1 / 2 BHK. Always `false` for buy. |
| `short_term_rent_inr` | `monthly_rent_inr × 1.25`, rounded to the nearest ₹100 (assumed 1-month premium; 99acres has no short-stay prices). `null` unless `short_term_eligible`. |
| `sale_price_inr` | Buy only (99acres asking price). `null` for rent. |
| `furnishing` | `"furnished"`, `"semi_furnished"`, `"unfurnished"` or `"unknown"` (decoded via the 99acres FURNISH facet). |
| `is_furnished` | `true` only when `furnishing == "furnished"`. |
| `bhk` | Integer 0–4. **0 = studio / 1 RK.** |
| `property_type` | 99acres label: Residential Apartment, Independent/Builder Floor, Independent House/Villa, Studio Apartment, Serviced Apartments. |
| `area_sqft` | Integer. |
| `source_id` | 99acres `PROP_ID` (attribution / dedupe). Dealer names, phones and other contact data are never stored. |
| `nearby_pois` | OpenStreetMap, straight-line km, for `hospital` (`amenity=hospital`, unnamed / labs / doctor practices excluded), `station` (`railway=station`: metro + rail, named only) and `park` (`leisure=park`). Each has `nearest_name`, `nearest_km`, `count_2km` (how many within 2 km). If the nearest park is unnamed it is reported as `"Unnamed Park"` (or the named park, if one is at most 0.3 km further). |
| `nearest_hospital_*` | Kept for backward compatibility; always equal to `nearby_pois.hospital`. |
| `winter_historical` | Nov–Feb over 3 winters (2023-24, 2024-25, 2025-26). PM2.5 µg/m³ and US AQI from Open-Meteo Air Quality; rain = Nov–Feb total mm; fog day = ≥3 hours of fog (weather code 45/48, DWD ICON model) between 00:00 and 10:00 IST. |
| `winter_live` | Refreshed by re-running the pipeline; `as_of` is local IST time. The Air Quality forecast only reaches 7 days; the fog forecast covers 16. Any value may be `null` if Open-Meteo had no data. |

### C. Search modes (`stay_type` in API requests)
* `"1_month"`: winter stay. Uses `winter_live` + `short_term_rent_inr`; only `short_term_eligible` listings.
* `"long_term"`: uses `winter_historical` + `monthly_rent_inr`; all rentals.
* `"buy"`: uses `winter_historical` + `sale_price_inr`; buy listings only.