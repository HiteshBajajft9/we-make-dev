"""Load data/processed/enriched_listings.json into the DynamoDB table WinterListings.

  python scripts/seed_dynamodb.py --dry-run          # validate + preview, touches no AWS
  python scripts/seed_dynamodb.py --create-table     # create table if missing, then write
  python scripts/seed_dynamodb.py                    # write (overwrites items with same keys)

Credentials come from your own `aws configure` profile, never from this repo.
Env: AWS_REGION (default ap-south-1), TABLE_NAME (default WinterListings).
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from decimal import Decimal
from pathlib import Path

from common import ENRICHED_FILE, TABLE_NAME
from schema import validate


def to_dynamo(item: dict) -> dict:
    """DynamoDB rejects Python floats: round-trip through JSON with Decimal."""
    return json.loads(json.dumps(item), parse_float=Decimal)


def ensure_table(dynamodb, name: str):
    existing = dynamodb.meta.client.list_tables()["TableNames"]
    if name in existing:
        print(f"table {name} already exists")
        return dynamodb.Table(name)
    print(f"creating table {name} (on-demand billing)")
    table = dynamodb.create_table(
        TableName=name,
        KeySchema=[{"AttributeName": "city", "KeyType": "HASH"},
                   {"AttributeName": "listing_id", "KeyType": "RANGE"}],
        AttributeDefinitions=[{"AttributeName": "city", "AttributeType": "S"},
                              {"AttributeName": "listing_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table.wait_until_exists()
    return table


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=ENRICHED_FILE)
    ap.add_argument("--dry-run", action="store_true", help="validate and preview only; no AWS calls")
    ap.add_argument("--create-table", action="store_true")
    args = ap.parse_args()

    items = json.loads(args.input.read_text(encoding="utf-8"))
    bad = {x.get("listing_id", "?"): errs for x in items if (errs := validate(x))}
    if bad:
        for lid, errs in bad.items():
            print(f"  {lid}: {errs}")
        raise SystemExit(f"{len(bad)} invalid items; nothing written")

    table_name = os.environ.get("TABLE_NAME", TABLE_NAME)
    region = os.environ.get("AWS_REGION", "ap-south-1")
    counts = Counter((x["city"], x["listing_type"]) for x in items)
    print(f"{len(items)} valid items for {table_name} in {region}: "
          + ", ".join(f"{c}/{t} {n}" for (c, t), n in sorted(counts.items())))

    if args.dry_run:
        sample = to_dynamo(items[0])
        print("dry run: no AWS calls made. First item as it would be written "
              f"({len(json.dumps(items[0]))} bytes, DynamoDB limit 400 KB):")
        print(json.dumps(sample, indent=2, ensure_ascii=False, default=str))
        return

    import boto3  # only needed for real writes

    dynamodb = boto3.resource("dynamodb", region_name=region)
    table = ensure_table(dynamodb, table_name) if args.create_table else dynamodb.Table(table_name)
    with table.batch_writer(overwrite_by_pkeys=["city", "listing_id"]) as batch:
        for item in items:
            batch.put_item(Item=to_dynamo(item))
    print(f"wrote {len(items)} items to {table_name}")


if __name__ == "__main__":
    main()
