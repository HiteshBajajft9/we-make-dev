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
  "mode": "short_term",
  "city": "Delhi-NCR",
  "about": "Winter intern near Cyber City, asthmatic",
  "strict": "Under ₹20k, hospital nearby",
  "flexible": "Less fog, quieter area",
  "clarification_answers": null,
  "use_smart_defaults": false
}
```

| Field | Type | Notes |
|---|---|---|
| `mode` | `"short_term"` \| `"long_term"` | `short_term` = 1-month winter stay (uses `winter_live` + `short_term_rent_inr`). `long_term` uses `winter_historical` + `monthly_rent_inr`. |
| `city` | string | Must match a `WinterListings.city` partition key (`"Delhi-NCR"`, `"Bangalore"`). |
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
      "listing": { "...": "full WinterListings item, exactly as AGENTS.md §3A" },
      "rent_for_mode_inr": 19500,
      "winter_score": {
        "total": 52,
        "aqi": 34,
        "fog": 50,
        "rain": 83,
        "basis": "live_14d"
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
| `winter_score.*` | 0–100, higher = more livable. `basis`: `"live_14d"` (short_term) or `"historical_3yr"` (long_term). |
| `notes` | Human-readable strings, e.g. "No listings matched every must-have." |

### Errors

`4xx/5xx` with `{ "error": "message" }`.

---

## Scoring reference (backend owns the real implementation)

Component scores, each clamped to 0–100:

* **aqi** = `100 × (1 − (pm25 − 15) / 235)` where pm25 is `forecast_14d_avg_pm25` (short_term) or `avg_pm25` (long_term)
* **fog** = `100 × (1 − fog_days / 10)` short_term (`forecast_14d_fog_days`), `100 × (1 − fog_days / 40)` long_term
* **rain** = `100 × (1 − avg_winter_rain_mm / 100)` (both modes; `winter_live` has no rain field)
* **total** = weighted sum with `constraints.weights`
* **match_score** = `0.6 × total + 0.2 × budget_fit + 0.2 × hospital_proximity`

The frontend mock (`frontend/src/mocks/mockApi.js`) mirrors this roughly so the UI looks realistic; the backend is the source of truth.
