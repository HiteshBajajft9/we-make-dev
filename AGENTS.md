# AGENTS.md — AI Coding Agent Instructions

Read this entire file before generating or modifying code. This is a 4-day hackathon project (WeMakeDevs × AWS Winter Hacks). Prioritize **working, clean, demo-ready MVP code** over over-engineering.

---

## 1. Hard Constraints
* **Zero Paid APIs:** Never introduce Google Maps API, Mapbox paid tiers, or paid real estate APIs.
* **Approved Free External APIs:**
  * **Weather & AQI:** Open-Meteo (Air Quality API, Forecast API, Historical Weather API) — no API key required.
  * **Hospitals / POIs:** OpenStreetMap Overpass API — no API key required.
  * **Maps:** Leaflet + OpenStreetMap tiles.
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
* **Partition Key:** `city` (String, e.g., `"Delhi-NCR"`, `"Bangalore"`)
* **Sort Key:** `listing_id` (String)
* **Attributes:**
```json
{
  "city": "Delhi-NCR",
  "listing_id": "del_001",
  "title": "2BHK Furnished near Cyber City",
  "locality": "DLF Phase 3, Gurgaon",
  "lat": 28.4946,
  "lng": 77.0895,
  "monthly_rent_inr": 22000,
  "short_term_rent_inr": 26400,
  "is_furnished": true,
  "bhk": 2,
  "nearest_hospital_km": 1.4,
  "nearest_hospital_name": "Narayana Superspeciality",
  "winter_historical": {
    "avg_pm25": 168,
    "avg_aqi": 245,
    "fog_days_per_winter": 24,
    "avg_winter_rain_mm": 18
  },
  "winter_live": {
    "current_aqi": 210,
    "forecast_14d_avg_pm25": 155,
    "forecast_14d_fog_days": 5
  }
}