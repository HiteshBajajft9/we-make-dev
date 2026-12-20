"""Lambda entry point for API Gateway (HTTP API v2 or REST v1 events). See API_CONTRACT.md."""
from __future__ import annotations

import base64
import json
import logging

import config
import constraint_parser
import repository
import scoring
import tradeoff

logging.getLogger().setLevel(logging.INFO)
STAY_TYPES = {"1_month", "long_term", "buy"}
CITIES = {"Gurgaon", "Mumbai"}
LEGACY_MODE_ALIASES = {"short_term": "1_month"}

if config.LLM_PROVIDER == "bedrock":
    import llm

    llm.warm_up()


def _response(status: int, body: dict | None) -> dict:
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": config.ALLOWED_ORIGIN,
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
        },
        "body": json.dumps(body, ensure_ascii=False) if body is not None else "",
    }


def search(req: dict) -> tuple[int, dict]:
    stay_type = req.get("stay_type")
    if stay_type is None:
        stay_type = req.get("mode")
    stay_type = LEGACY_MODE_ALIASES.get(stay_type, stay_type)
    city = req.get("city")
    if stay_type not in STAY_TYPES:
        return 400, {"error": f"stay_type must be one of {sorted(STAY_TYPES)}"}
    if not city:
        return 400, {"error": "city is required"}
    if city not in CITIES:
        return 400, {"error": f"city must be one of {sorted(CITIES)}"}

    mode = "short_term" if stay_type == "1_month" else "long_term"
    parser_req = {**req, "stay_type": stay_type, "mode": mode}

    parsed = constraint_parser.parse(parser_req)
    if parsed["status"] == "CLARIFY":
        return 200, parsed

    constraints = parsed["constraints"]
    listings = [
        listing for listing in repository.get_listings(city)
        if stay_type in listing.get("stay_types", [])
    ]
    results = scoring.rank(listings, constraints, stay_type, config.MAX_RESULTS)
    notes = []
    if not listings:
        notes.append(f"No listings found for {city}.")
    elif not results:
        notes.append("No listings matched every must-have. Try a higher budget or a larger hospital distance.")
    tradeoff.add_summaries(results, constraints, stay_type)
    return 200, {"status": "READY", "constraints": constraints, "results": results, "notes": notes}


def lambda_handler(event, context=None):
    method = event.get("requestContext", {}).get("http", {}).get("method") or event.get("httpMethod", "GET")
    path = event.get("rawPath") or event.get("path") or "/"

    if method == "OPTIONS":
        return _response(204, None)
    if method == "GET" and path.endswith("/health"):
        return _response(200, {"ok": True})
    if method == "POST" and path.endswith("/search"):
        raw = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw).decode("utf-8")
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            return _response(400, {"error": "body must be JSON"})
        if not isinstance(req, dict):
            return _response(400, {"error": "body must be a JSON object"})
        try:
            status, body = search(req)
        except Exception:
            logging.exception("search failed")
            return _response(500, {"error": "internal error"})
        return _response(status, body)
    return _response(404, {"error": f"no route for {method} {path}"})
