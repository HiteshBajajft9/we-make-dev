# API Contract — Frontend ↔ Backend

> **Status: proposed scaffold contract.** AGENTS.md §3 currently defines only the
> `WinterListings` DynamoDB item. This file defines the HTTP API that `/frontend`
> and `/backend` both code against. Changes need agreement from Person B (backend)
> and Person C (frontend), same as AGENTS.md §3.

Base URL: API Gateway HTTP API (`VITE_API_BASE_URL` in the frontend).
Local backend: `http://localhost:8787`.

---

## `GET /health`

```json
{ "ok": true }
```

## `POST /search`

One endpoint drives the whole flow. It never asks the user a follow-up question: anything
they don't mention isn't filtered on, so a search without a budget returns every price.

### Request

```json
{
  "stay_type": "1_month",
  "city": "Gurgaon",
  "about": "Winter intern near Cyber City, asthmatic, would like a metro nearby",
  "strict": "Under ₹20k, hospital nearby"
}
```

| Field | Type | Notes |
|---|---|---|
| `stay_type` | `"1_month"` \| `"long_term"` \| `"buy"` | `"1_month"` uses `winter_live` + `short_term_rent_inr`; `"long_term"` uses `winter_historical` + `monthly_rent_inr`; `"buy"` uses `winter_historical` + `sale_price_inr`. The backend also accepts legacy `mode` as a fallback. |
| `city` | `"Gurgaon"` \| `"Mumbai"` | Must match a `WinterListings.city` partition key. |
| `about`, `strict` | string | Free text from the 2 boxes. May be empty. Wishes go in `about`, must-haves in `strict`. (`flexible` from older clients is added to `about`.) |

### Response — `READY`

```json
{
  "status": "READY",
  "constraints": {
    "max_rent_inr": 20000,
    "min_bhk": null,
    "furnished_required": false,
    "max_hospital_km": 3,
    "max_station_km": null,
    "max_park_km": null,
    "wanted_places": ["hospital", "station"],
    "max_area_km": null,
    "unknown_area": null,
    "weather_mentioned": ["air"],
    "health_sensitive": true,
    "near_locality": "Cyber City",
    "weights": { "aqi": 0.6, "fog": 0.3, "rain": 0.1 }
  },
  "results": [
    {
      "listing": {
        "city": "Gurgaon",
        "listing_id": "gur_002",
        "listing_type": "rent",
        "stay_types": ["1_month", "long_term"],
        "locality": "DLF Phase 4, Gurgaon",
        "nearby_pois": {
          "hospital": { "nearest_name": "SCI Hospital", "nearest_km": 0.6, "count_2km": 11 },
          "station": { "nearest_name": "Sector 42-43", "nearest_km": 0.83, "count_2km": 5 },
          "park": { "nearest_name": "Warizabad Ecorestoration Park", "nearest_km": 0.53, "count_2km": 51 }
        }
      },
      "price_inr": 19500,
      "winter_score": {
        "total": 52,
        "aqi": 34,
        "fog": 50,
        "rain": 83,
        "basis": "live_forecast"
      },
      "match_score": 61,
      "area_km": 2.4,
      "tradeoff_summary": "Cheapest furnished option under ₹20k, 3.1 km to Medanta; air is still poor (PM2.5 ~158), so keep a purifier."
    }
  ],
  "notes": []
}
```

| Field | Notes |
|---|---|
| `results` | Every listing that passes all **strict** constraints (no limit), by `winter_score.total` desc, then `match_score` desc. The site can also sort by match. |
| `constraints.max_rent_inr` | `null` when the user gave no budget: no price filter, and budget is left out of `match_score`. |
| `constraints.max_hospital_km`, `max_station_km`, `max_park_km` | Must-have distances, from the **strict** box only. "Nearby" without a distance = 3 / 3 / 1 km. `null` = no filter. |
| `constraints.wanted_places` | Any of `"hospital"`, `"station"`, `"park"` mentioned in either box. Closer homes get a higher match, and the cards show them. |
| `constraints.weather_mentioned` | Any of `"air"`, `"fog"`, `"rain"` the user mentioned (health needs count as air). If not empty, the winter score counts as mentioned in `match_score`. |
| `constraints.near_locality`, `max_area_km`, `unknown_area` | The area they named, as found in `backend/src/areas.json`. `max_area_km` is set only from the **strict** box (5 km if no distance is given). A name we don't have goes in `unknown_area`, isn't scored, and adds a note. |
| `area_km` | Straight-line km from the listing to `near_locality`, or `null`. |
| `price_inr` | `"1_month"` = `short_term_rent_inr`; `"long_term"` = `monthly_rent_inr`; `"buy"` = `sale_price_inr`. May be `null`. |
| `winter_score.*` | 0–100, higher = more livable. `basis`: `"live_forecast"` for `"1_month"` or `"historical_3yr"` for `"long_term"` and `"buy"`. |
| `notes` | Human-readable strings, e.g. "No listings matched every must-have." |

### Errors

`4xx/5xx` with `{ "error": "message" }`.

---

## Scoring reference (backend owns the real implementation)

Component scores, each clamped to 0–100:

* **1-month PM2.5** = mean of non-null `winter_live.forecast_7d_avg_pm25` and `winter_live.past_30d_avg_pm25`.
* **aqi** = `100 × (1 − (pm25 − 15) / 235)`, using the 1-month mean PM2.5 or `winter_historical.avg_pm25` for `"long_term"` and `"buy"`.
* **fog** = `100 × (1 − fog_days / 10)` for `"1_month"` using `winter_live.forecast_16d_fog_days`; `100 × (1 − fog_days / 60)` for `"long_term"` and `"buy"` using `winter_historical.fog_days_per_winter`.
* **rain** = `100 × (1 − avg_winter_rain_mm / 100)` using `winter_historical.avg_winter_rain_mm`.
* **total** = weighted sum with `constraints.weights`
* **match_score**: winter (`total`), budget, area, hospital, station and park all count the same way.
  * Each one the user did **not** mention gets 7%; the ones they did mention share the rest equally.
  * Nothing mentioned: winter, hospital, station and park count equally (25% each).
  * Budget only takes part when one was given. Every home within it gets 100; cheaper is not better.
  * Area (`100 × (1 − area_km / 10)`) only takes part when one was named and found.
  * Hospital, station and park = `100 × (1 − nearest_km / 5)`.

If a component input is missing or `null`, that component receives a neutral score of `50`. The 1-month PM2.5 component is `50` when neither live PM2.5 value is available. Historical basis values receive `50` when their corresponding historical field is `null`. In match_score, a place with no known distance receives 50.

The frontend mock (`frontend/src/mocks/mockApi.js`) mirrors this roughly so the UI looks realistic; the backend is the source of truth.
