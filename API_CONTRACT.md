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

One endpoint drives the whole flow. The **AI clarification loop is max 1 round**:
if the request carries `clarification_answers` or `use_smart_defaults: true`,
the backend MUST return `READY`.

### Request

```json
{
  "stay_type": "1_month",
  "city": "Gurgaon",
  "about": "Winter intern near Cyber City, asthmatic",
  "strict": "Under ₹20k, hospital nearby",
  "flexible": "Less fog, quieter area",
  "clarification_answers": null,
  "use_smart_defaults": false
}
```

| Field | Type | Notes |
|---|---|---|
| `stay_type` | `"1_month"` \| `"long_term"` \| `"buy"` | `"1_month"` uses `winter_live` + `short_term_rent_inr`; `"long_term"` uses `winter_historical` + `monthly_rent_inr`; `"buy"` uses `winter_historical` + `sale_price_inr`. The backend also accepts legacy `mode` as a fallback. |
| `city` | `"Gurgaon"` \| `"Mumbai"` | Must match a `WinterListings.city` partition key. |
| `about`, `strict`, `flexible` | string | Free text from the 3 boxes. May be empty. |
| `clarification_answers` | object \| null | `{ "<question.id>": "<user answer>" }` from the clarification card. |
| `use_smart_defaults` | boolean | User clicked "Use smart defaults". |

### Response — `CLARIFY`

```json
{
  "status": "CLARIFY",
  "questions": [
    {
      "id": "max_hospital_km",
      "question": "How close should the nearest hospital be?",
      "suggested_default": "3 km"
    }
  ],
  "constraints": { "...": "partial Constraints, see below" }
}
```

At most **2** questions. Known question ids: `max_rent_inr`, `max_hospital_km`.

### Response — `READY`

```json
{
  "status": "READY",
  "constraints": {
    "max_rent_inr": 20000,
    "min_bhk": null,
    "furnished_required": false,
    "max_hospital_km": 3,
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
      "tradeoff_summary": "Cheapest furnished option under ₹20k, 3.1 km to Medanta; air is still poor (PM2.5 ~158), so keep a purifier."
    }
  ],
  "notes": []
}
```

| Field | Notes |
|---|---|
| `results` | Sorted by `match_score` desc, max 10. Only listings that pass every **strict** constraint. |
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
* **match_score** = `0.6 × total + 0.2 × budget_fit + 0.2 × hospital_proximity`

If a component input is missing or `null`, that component receives a neutral score of `50`. The 1-month PM2.5 component is `50` when neither live PM2.5 value is available. Historical basis values receive `50` when their corresponding historical field is `null`. For match_score, budget_fit receives a neutral score of 50 when price_inr is null, or max_rent_inr is missing, null, or non-positive. Hospital proximity also receives 50 when nearest_hospital_km is null.

The frontend mock (`frontend/src/mocks/mockApi.js`) mirrors this roughly so the UI looks realistic; the backend is the source of truth.
