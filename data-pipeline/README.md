# data-pipeline (Person A)

Builds the `WinterListings` DynamoDB table (contract: AGENTS.md §3A). Everything slow or
rate-limited (Overpass, Open-Meteo history) happens **here, once**, never per user request.

## Setup

```bash
cd data-pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
aws configure            # your own IAM user; never commit credentials
```

## Fastest path: seed demo data now

Lets backend/frontend hit real DynamoDB before the real pipeline is done:

```bash
cd scripts
python 05_seed_dynamodb.py --create-table --input ../sample/listings.sample.json
```

## Full pipeline

Put the Kaggle CSV in `data/raw/` (gitignored), then from `scripts/`:

| Step | Script | Output (`data/processed/`) | External API |
|---|---|---|---|
| 1 | `01_clean_kaggle.py --csv ../data/raw/House_Rent_Dataset.csv` | `01_clean.json` | Overpass (locality geocode, cached) |
| 2 | `02_enrich_hospitals.py` | `02_hospitals.json` | Overpass: **1 query per city** |
| 3 | `03_enrich_winter_historical.py` | `03_historical.json` | Open-Meteo Air Quality + Historical Weather |
| 4 | `04_enrich_winter_live.py` | `listings.json` | Open-Meteo Air Quality + Forecast (re-run daily) |
| 5 | `05_seed_dynamodb.py [--create-table] [--dry-run]` | DynamoDB | — |

* Every HTTP response is cached in `data/cache/` (gitignored), so re-runs are free and don't hit rate limits.
* Listings are snapped to a ~11 km grid for Open-Meteo calls, so 100 flats ≈ 10 calls.
* `01` can't geocode a locality? Add it to `data/locality_coords.csv`.
* Kaggle CSV has different column names? Edit `COLUMN_MAP` in `01_clean_kaggle.py`.

## Known approximations (say so in the write-up)

* `avg_aqi` / `current_aqi` are **US AQI** from Open-Meteo, not Indian NAQI.
* Fog days use a proxy (weather code 45/48, or RH ≥ 95 % + calm wind + dew point spread ≤ 1 °C, 00–10 h).
* `forecast_14d_avg_pm25` averages the Air Quality forecast, which covers ~5–7 days, not 14.
* `short_term_rent_inr` = `monthly_rent_inr × 1.2` (Kaggle has no short-stay prices).
