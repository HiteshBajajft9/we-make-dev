# data-pipeline (Person A)

Builds the `WinterListings` data (contract: AGENTS.md §3A) from the 99acres Kaggle dump for
**Gurgaon + Mumbai**, rent + buy. Everything slow or rate-limited (Overpass, Open-Meteo
history) happens **here, once**, never per user request.

**Just need the data?** Use [`data/processed/enriched_listings.json`](data/processed/enriched_listings.json)
(100 listings, committed). No setup needed.

## Setup

```bash
cd data-pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```

Put the raw files in `data/raw/` (gitignored, never pushed):
`gurgaon_10k.csv`, `mumbai.csv`, and the facets zip unpacked so lookups live in `data/raw/facets/facets/*.csv`.

## Run (from `data-pipeline/`)

| Step | Script | Output (`data/processed/`) | External API |
|---|---|---|---|
| 1 | `scripts/01_clean_sample.py` | `01_sampled.json` | none |
| 2 | `scripts/02_enrich_pois.py` | `02_pois.json` | Overpass: **1 combined POST per city** (hospitals + stations + parks), sequential |
| 3 | `scripts/03_enrich_winter_historical.py` | `03_historical.json` | Open-Meteo Air Quality + Historical Forecast |
| 4 | `scripts/04_enrich_winter_live.py` | `04_live.json` | Open-Meteo Air Quality + Forecast (re-run to refresh) |
| 5 | `scripts/05_assemble.py` | **`enriched_listings.json`** (committed) | none, validates the contract |
| 6 | `scripts/06_build_areas.py` | `backend/src/areas.json` (named areas, committed) | Overpass: 1 POST per city |
| 7 | `scripts/seed_dynamodb.py --dry-run` | preview only | none |
| 8 | `scripts/seed_dynamodb.py [--create-table]` | DynamoDB `WinterListings` | AWS (your own `aws configure` profile) |

* Every API response is cached in `data/cache/` (gitignored). Re-runs are free; live data is cached per day.
* Step 1 uses a fixed random seed, so everyone gets the same 100 listings.
* Timing on a cold cache: step 2 ~1–10 min (depends on Overpass load), step 3 ~5 min, step 4 ~1 min (20 points per request).
  Cached re-runs take seconds.

## How the sample is picked (step 1)

Keep only rent (`PREFERENCE=R`) and sale (`S`) rows (Mumbai PG beds dropped), apartments / builder floors /
villas / studios / serviced apartments, 0–4 BHK (0 = studio / 1 RK), coordinates inside the city box
(Mumbai = core Mumbai + Thane + Navi Mumbai), a single price that matches the display text, rent ₹5k–₹3L,
sale ₹20 L–₹20 Cr. Then per city: 15 one-month-eligible rentals (incl. 2 studios where available),
10 other rentals (incl. 4 unfurnished), 25 for sale, max 2 per locality per group.
Dealer names, phones, photos and descriptions are never copied.

## Known approximations (say so in the write-up)

* `short_term_rent_inr` = `monthly_rent_inr × 1.25`, rounded to ₹100 (99acres has no short-stay prices).
* `avg_aqi` / `current_aqi` are **US AQI** from Open-Meteo (CAMS model), not Indian NAQI or station readings.
* Fog days = ≥3 foggy hours (weather code 45/48) between 00:00–10:00 IST from the DWD **ICON** model.
  The default model's archive reports almost no fog before winter 2025-26, so it isn't used for fog.
  Forecast days beyond ICON's ~8-day range use the default model (code 45/48 or visibility < 1 km).
* Historical values use a 0.1° (~11 km) grid: the weather/air models are 9–45 km, so a finer grid gives the
  same numbers for many more requests. Live values use 2-decimal (~1 km) rounding.
* POI distances are straight-line to the nearest OSM-tagged hospital (labs / doctor practices excluded),
  railway/metro station, or park. OSM coverage varies, especially for small parks.
* If overpass-api.de is at capacity, step 2 alternates with the public mirror overpass.kumi.systems (same OSM data).
