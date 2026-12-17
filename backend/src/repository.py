"""Read listings for a city from DynamoDB or the local fixture."""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import config

_FIXTURE = Path(__file__).parent / "fixtures" / "listings.json"


def _undecimal(obj):
    if isinstance(obj, list):
        return [_undecimal(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _undecimal(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        return int(obj) if obj == obj.to_integral_value() else float(obj)
    return obj


def get_listings(city: str) -> list[dict]:
    if config.LISTINGS_SOURCE == "dynamodb":
        import boto3
        from boto3.dynamodb.conditions import Key

        table = boto3.resource("dynamodb", region_name=config.AWS_REGION).Table(config.TABLE_NAME)
        items, kwargs = [], {"KeyConditionExpression": Key("city").eq(city)}
        while True:
            page = table.query(**kwargs)
            items += page["Items"]
            if "LastEvaluatedKey" not in page:
                break
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        return _undecimal(items)

    return [x for x in json.loads(_FIXTURE.read_text(encoding="utf-8")) if x["city"] == city]
