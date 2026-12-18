import json

import pytest

import constraint_parser
import scoring
from handler import lambda_handler
from repository import get_listings

BASE = {"mode": "short_term", "city": "Delhi-NCR",
        "about": "Winter intern near Cyber City, asthmatic",
        "strict": "Under ₹20k, hospital nearby", "flexible": "Less fog, quieter area"}


def post(body):
    resp = lambda_handler({"rawPath": "/search", "body": json.dumps(body),
                           "requestContext": {"http": {"method": "POST"}}})
    return resp["statusCode"], json.loads(resp["body"])


def test_extract_rupees():
    assert constraint_parser.extract_rupees("Under ₹20k") == 20000
    assert constraint_parser.extract_rupees("budget 1.5 lakh") == 150000
    assert constraint_parser.extract_rupees("Rs 18,000 max") == 18000
    assert constraint_parser.extract_rupees("2bhk within 3 km") is None


def test_vague_hospital_asks_one_question():
    status, body = post(BASE)
    assert status == 200 and body["status"] == "CLARIFY"
    assert [q["id"] for q in body["questions"]] == ["max_hospital_km"]
    assert body["constraints"]["health_sensitive"] is True


def test_answers_give_ready_and_respect_strict():
    status, body = post({**BASE, "clarification_answers": {"max_hospital_km": "3 km"}})
    assert body["status"] == "READY"
    assert body["constraints"]["max_hospital_km"] == 3
    for r in body["results"]:
        assert r["rent_for_mode_inr"] <= 20000
        assert r["listing"]["nearest_hospital_km"] <= 3
        assert r["tradeoff_summary"]
    scores = [r["match_score"] for r in body["results"]]
    assert scores == sorted(scores, reverse=True)


def test_empty_clarification_answers_give_ready():
    status, body = post({**BASE, "clarification_answers": {}})
    assert status == 200 and body["status"] == "READY"


def test_smart_defaults_fill_missing_budget():
    status, body = post({**BASE, "strict": "", "use_smart_defaults": True})
    assert body["status"] == "READY"
    assert body["constraints"]["max_rent_inr"] == 25000


def test_bangalore_scores_cleaner_than_delhi():
    blr = scoring.winter_score(get_listings("Bangalore")[0], "long_term")
    dli = scoring.winter_score(get_listings("Delhi-NCR")[0], "long_term")
    assert blr["total"] > dli["total"]
    assert blr["basis"] == "historical_3yr"


def test_bad_mode_is_400():
    status, body = post({**BASE, "mode": "weekly"})
    assert status == 400 and "error" in body


@pytest.mark.parametrize("body", [[], "not an object", 42, None])
def test_non_object_json_body_is_400(body):
    status, response = post(body)
    assert status == 400
    assert response == {"error": "body must be a JSON object"}


def test_match_score_uses_only_contract_components():
    listing = get_listings("Delhi-NCR")[0]
    constraints = {"max_rent_inr": 30000, "near_locality": "Cyber City"}
    winter = {"total": 70}
    rent = scoring.rent_for_mode(listing, "short_term")
    budget_fit = max(0, min(100, 100 * (1.5 - rent / constraints["max_rent_inr"])))
    hospital = max(0, min(100, 100 * (1 - listing["nearest_hospital_km"] / 10)))
    expected = int(round(0.6 * winter["total"] + 0.2 * budget_fit + 0.2 * hospital))

    assert scoring.match_score(listing, winter, constraints, "short_term") == expected
