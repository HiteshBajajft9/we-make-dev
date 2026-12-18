import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import config
import constraint_parser
import llm
import scoring
import tradeoff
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


def test_bedrock_timeout_during_parse_falls_back_to_rules(monkeypatch):
    client = Mock()
    client.messages.create.side_effect = TimeoutError("request timed out")
    monkeypatch.setattr(config, "LLM_PROVIDER", "bedrock")
    monkeypatch.setattr(llm, "_get_client", lambda: client)

    status, body = post(BASE)

    assert status == 200 and body["status"] == "CLARIFY"
    assert body["questions"][0]["id"] == "max_hospital_km"
    assert client.messages.create.call_args.kwargs["max_tokens"] == 600


@pytest.mark.parametrize(
    ("timeout", "retries", "expected_timeout", "expected_retries"),
    [(None, None, 8.0, 0), ("5.5", "2", 5.5, 2)],
)
def test_bedrock_client_reads_timeout_and_retry_settings(
    monkeypatch, timeout, retries, expected_timeout, expected_retries
):
    client_factory = Mock(return_value=Mock())
    monkeypatch.setitem(
        sys.modules, "anthropic", SimpleNamespace(AnthropicBedrockMantle=client_factory)
    )
    monkeypatch.setattr(llm, "_client", None)
    if timeout is None:
        monkeypatch.delenv("BEDROCK_TIMEOUT_SECONDS", raising=False)
    else:
        monkeypatch.setenv("BEDROCK_TIMEOUT_SECONDS", timeout)
    if retries is None:
        monkeypatch.delenv("BEDROCK_MAX_RETRIES", raising=False)
    else:
        monkeypatch.setenv("BEDROCK_MAX_RETRIES", retries)

    llm._get_client()

    client_factory.assert_called_once_with(
        aws_region=config.BEDROCK_REGION,
        timeout=expected_timeout,
        max_retries=expected_retries,
    )


def test_bedrock_timeout_during_summaries_uses_templates(monkeypatch):
    parser_result = {
        "status": "READY",
        "questions": [],
        "constraints": {
            "max_rent_inr": 20000,
            "min_bhk": None,
            "furnished_required": False,
            "max_hospital_km": 3,
            "health_sensitive": True,
            "near_locality": "Cyber City",
            "weights": {"aqi": 0.7, "fog": 0.2, "rain": 0.1},
        },
    }
    parser_response = SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text=json.dumps(parser_result))],
    )
    client = Mock()
    client.messages.create.side_effect = [parser_response, TimeoutError("request timed out")]
    monkeypatch.setattr(config, "LLM_PROVIDER", "bedrock")
    monkeypatch.setattr(llm, "_get_client", lambda: client)

    status, body = post({**BASE, "clarification_answers": {"max_hospital_km": "3 km"}})

    assert status == 200 and body["status"] == "READY"
    assert len(client.messages.create.call_args_list) == 2
    assert client.messages.create.call_args_list[0].kwargs["max_tokens"] == 600
    assert client.messages.create.call_args_list[1].kwargs["max_tokens"] == 800
    for result in body["results"]:
        assert result["tradeoff_summary"] == tradeoff.template_summary(result, "short_term")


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
