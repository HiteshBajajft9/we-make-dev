"""Step 5: create the WinterListings table (optional) and write listings into it.

Validates every item against the AGENTS.md §3A contract before writing.

Usage:
  python scripts/05_seed_dynamodb.py --create-table --input sample/listings.sample.json   # demo data
  python scripts/05_seed_dynamodb.py                                                      # real data
Env: AWS_REGION (default ap-south-1), TABLE_NAME (default WinterListings), AWS creds via `aws configure`.
"""
from __future__ import annotations

import argparse
import json
import os
from decimal import Decimal

import boto3

from common import PROCESSED_DIR, TABLE_NAME

REQUIRED = {
    "city": str, "listing_id": str, "title": str, "locality": str, "lat": (int, float), "lng": (int, float),
    "monthly_rent_inr": int, "short_term_rent_inr": int, "is_furnished": bool, "bhk": int,
    "nearest_hospital_km": (int, float), "nearest_hospital_name": str,
    "winter_historical": dict, "winter_live": dict,
}
HIST_KEYS = {"avg_pm25", "avg_aqi", "fog_days_per_winter", "avg_winter_rain_mm"}
LIVE_KEYS = {"current_aqi", "forecast_14d_avg_pm25", "forecast_14d_fog_days"}


def validate(item: dict) -> list[str]:
    errs = [f"{k}: missing or wrong type" for k, t in REQUIRED.items() if not isinstance(item.get(k), t)]
    if isinstance(item.get("winter_historical"), dict) and HIST_KEYS - item["winter_historical"].keys():
        errs.append(f"winter_historical missing {HIST_KEYS - item['winter_historical'].keys()}")
    if isinstance(item.get("winter_live"), dict) and LIVE_KEYS - item["winter_live"].keys():
        errs.append(f"winter_live missing {LIVE_KEYS - item['winter_live'].keys()}")
    return errs


def create_table(ddb, name: str) -> None:
    existing = ddb.meta.client.list_tables()["TableNames"]
    if name in existing:
        print(f"table {name} already exists")
        return
    table = ddb.create_table(
        TableName=name,
        KeySchema=[{"AttributeName": "city", "KeyType": "HASH"},
                   {"AttributeName": "listing_id", "KeyType": "RANGE"}],
        AttributeDefinitions=[{"AttributeName": "city", "AttributeType": "S"},
                              {"AttributeName": "listing_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table.wait_until_exists()
    print(f"created table {name}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(PROCESSED_DIR / "listings.json"))
    ap.add_argument("--create-table", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="validate only")
    args = ap.parse_args()

    raw = open(args.input, encoding="utf-8").read()
    items = json.loads(raw)
    bad = {i.get("listing_id", f"#{n}"): e for n, i in enumerate(items) if (e := validate(i))}
    if bad:
        for lid, errs in bad.items():
            print(f"INVALID {lid}: {errs}")
        raise SystemExit(1)
    print(f"{len(items)} items valid")
    if args.dry_run:
        return

    name = os.environ.get("TABLE_NAME", TABLE_NAME)
    ddb = boto3.resource("dynamodb", region_name=os.environ.get("AWS_REGION", "ap-south-1"))
    if args.create_table:
        create_table(ddb, name)
    with ddb.Table(name).batch_writer() as batch:
        for item in json.loads(raw, parse_float=Decimal):  # DynamoDB needs Decimal, not float
            batch.put_item(Item=item)
    print(f"wrote {len(items)} items to {name}")


if __name__ == "__main__":
    main()
