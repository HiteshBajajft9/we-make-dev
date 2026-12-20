import io
import json
import sys
import urllib.error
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

BASE = {"stay_type": "1_month", "city": "Gurgaon",
        "about": "Winter intern near Cyber City, asthmatic",
        "strict": "Under ₹100k, hospital nearby", "flexible": "Less fog, quieter area"}


@pytest.fixture(autouse=True)
def isolate_llm(monkeypatch):
    """No test may inherit a real Gemini key or another test's Bedrock cooldown."""
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    monkeypatch.setattr(llm, "_bedrock_retry_at", 0.0)


def post(body):
    resp = lambda_handler({"rawPath": "/search", "body": json.dumps(body),
                           "requestContext": {"http": {"method": "POST"}}})
    return resp["statusCode"], json.loads(resp["body"])


def test_extract_rupees():
    assert constraint_parser.extract_rupees("Under ₹20k") == 20000
    assert constraint_parser.extract_rupees("budget 1.5 lakh") == 150000
    assert constraint_parser.extract_rupees("budget 2.5 L") == 250000
    assert constraint_parser.extract_rupees("1.5 lac") == 150000
    assert constraint_parser.extract_rupees("Under ₹1.2 crore") == 12000000
    assert constraint_parser.extract_rupees("budget 2 cr") == 20000000
    assert constraint_parser.extract_rupees("Rs 18,000 max") == 18000
    assert constraint_parser.extract_rupees("2bhk within 3 km") is None


@pytest.mark.parametrize(
    ("about", "strict", "expected"),
    [
        ("DLF Phase", "", "DLF Phase"),
        ("  dLf   Phase 4  ", "", "dLf Phase 4"),
        ("Powai", "", "Powai"),
        ("Winter intern near DLF Phase 3, asthmatic", "", "DLF Phase 3"),
        ("", "near Sector 56, hospital nearby", "Sector 56"),
        ("2bhk", "", None),
        ("furnished", "", None),
        ("hospital nearby", "", None),
        ("", "hospital nearby", None),
        ("", "2bhk", None),
        ("", "furnished", None),
    ],
)
def test_rules_parser_recognizes_localities_only_from_bare_about_or_near_phrases(
    about, strict, expected
):
    parsed = constraint_parser.parse_with_rules({"about": about, "strict": strict})

    assert parsed["constraints"]["near_locality"] == expected


@pytest.mark.parametrize(
    ("preferred", "locality", "expected"),
    [
        (" DLF   Phase ", " dlf phase 3, Gurgaon", True),
        ("Sector 5", "Sector 50, Gurgaon", False),
        ("sector 5", "  SECTOR   5, Gurgaon", True),
    ],
)
def test_locality_prefix_matching_respects_alphanumeric_boundaries(
    preferred, locality, expected
):
    assert scoring._matches_locality({"locality": locality}, preferred) is expected


def test_rank_prioritizes_locality_prefix_then_match_score_and_keeps_hospital_filter(monkeypatch):
    listings = [
        {
            "listing_id": "outside_high",
            "locality": "Sector 56, Gurgaon",
            "monthly_rent_inr": 20000,
            "nearest_hospital_km": 1,
            "test_match_score": 99,
        },
        {
            "listing_id": "dlf_low",
            "locality": "DLF Phase 3, Gurgaon",
            "monthly_rent_inr": 25000,
            "nearest_hospital_km": 1,
            "test_match_score": 70,
        },
        {
            "listing_id": "dlf_high",
            "locality": "  dLf   phase 4, Gurgaon",
            "monthly_rent_inr": 25000,
            "nearest_hospital_km": 1,
            "test_match_score": 80,
        },
        {
            "listing_id": "outside_low",
            "locality": "Sector 37, Gurgaon",
            "monthly_rent_inr": 25000,
            "nearest_hospital_km": 1,
            "test_match_score": 40,
        },
        {
            "listing_id": "dlf_hospital_too_far",
            "locality": "DLF Phase 2, Gurgaon",
            "monthly_rent_inr": 25000,
            "nearest_hospital_km": 3.1,
            "test_match_score": 100,
        },
        {
            "listing_id": "within_locality_budget",
            "locality": "DLF Phase 5, Gurgaon",
            "monthly_rent_inr": 30001,
            "nearest_hospital_km": 1,
            "test_match_score": 100,
        },
    ]
    monkeypatch.setattr(
        scoring,
        "match_score",
        lambda listing, ws, constraints, stay_type: listing["test_match_score"],
    )

    results = scoring.rank(
        listings,
        {
            "near_locality": "  DLF   phase ",
            "max_rent_inr": 30000,
            "max_hospital_km": 3,
        },
        "long_term",
    )

    assert [r["listing"]["listing_id"] for r in results] == [
        "dlf_high",
        "dlf_low",
        "outside_high",
        "outside_low",
    ]
    assert [r["match_score"] for r in results] == [80, 70, 99, 40]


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
        assert r["price_inr"] <= 100000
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
            "max_rent_inr": 100000,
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
        assert result["tradeoff_summary"] == tradeoff.template_summary(result, "1_month")


def _use_gemini(monkeypatch, reply):
    """Bedrock always fails; Gemini answers with `reply` (a candidate dict or an exception)."""
    client = Mock()
    client.messages.create.side_effect = RuntimeError("model does not exist")
    urlopen = Mock()
    if isinstance(reply, Exception):
        urlopen.side_effect = reply
    else:
        urlopen.side_effect = lambda *a, **k: io.BytesIO(json.dumps({"candidates": [reply]}).encode())
    monkeypatch.setattr(config, "LLM_PROVIDER", "bedrock")
    monkeypatch.setattr(config, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(llm, "_get_client", lambda: client)
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
    return client, urlopen


def test_gemini_answers_when_bedrock_fails(monkeypatch):
    listing_id = get_listings("Gurgaon")[0]["listing_id"]
    reply = {"finishReason": "STOP", "content": {"parts": [
        {"text": "thinking...", "thought": True},
        {"text": json.dumps({"summaries": [{"listing_id": listing_id, "summary": "From Gemini"}]})},
    ]}}
    client, urlopen = _use_gemini(monkeypatch, reply)

    for _ in range(2):
        out = llm.call_json("system", {"q": 1}, {"type": "object"})
        assert out["summaries"][0]["summary"] == "From Gemini"

    # The failed Bedrock call starts a cooldown, so the second call goes straight to Gemini.
    assert client.messages.create.call_count == 1
    request = urlopen.call_args.args[0]
    assert request.get_header("X-goog-api-key") == "test-key"
    assert "test-key" not in request.full_url


@pytest.mark.parametrize("reply", [
    TimeoutError("timed out"),
    {"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "{"}]}},
])
def test_rules_answer_when_bedrock_and_gemini_fail(monkeypatch, reply):
    _use_gemini(monkeypatch, reply)
    status, body = post({**BASE, "clarification_answers": {"max_hospital_km": "3 km"}})
    assert status == 200 and body["status"] == "READY"
    for result in body["results"]:
        assert result["tradeoff_summary"] == tradeoff.template_summary(result, "1_month")


def _llm_says(monkeypatch, **overrides):
    constraints = {"max_rent_inr": 30000, "min_bhk": None, "furnished_required": False,
                   "max_hospital_km": None, "health_sensitive": True, "near_locality": None,
                   "weights": {"aqi": 0.6, "fog": 0.3, "rain": 0.1}, **overrides}
    monkeypatch.setattr(config, "LLM_PROVIDER", "bedrock")
    monkeypatch.setattr(llm, "call_json", lambda *a, **k: {
        "status": "READY", "questions": [], "constraints": constraints})


def test_llm_cannot_skip_the_hospital_question_or_invent_must_haves(monkeypatch):
    _llm_says(monkeypatch, min_bhk=1, furnished_required=True, max_hospital_km=3)
    req = {**BASE, "strict": "Under ₹30k, hospital nearby"}

    parsed = constraint_parser.parse(req)
    assert parsed["status"] == "CLARIFY"
    assert [q["id"] for q in parsed["questions"]] == ["max_hospital_km"]

    constraints = constraint_parser.parse({**req, "clarification_answers": {"max_hospital_km": "2 km"}})["constraints"]
    assert constraints["max_hospital_km"] == 2
    assert constraints["min_bhk"] is None and constraints["furnished_required"] is False


def test_llm_must_haves_the_user_asked_for_are_kept(monkeypatch):
    _llm_says(monkeypatch, min_bhk=2, furnished_required=True, max_hospital_km=2)
    parsed = constraint_parser.parse(
        {**BASE, "strict": "Furnished, two bedrooms, under ₹30k, hospital within two kilometres"})
    assert parsed["status"] == "READY"
    constraints = parsed["constraints"]
    assert (constraints["min_bhk"], constraints["furnished_required"], constraints["max_hospital_km"]) == (2, True, 2)


def test_gemini_is_retried_once_when_overloaded(monkeypatch):
    reply = {"finishReason": "STOP", "content": {"parts": [{"text": '{"ok": true}'}]}}
    _, urlopen = _use_gemini(monkeypatch, reply)
    urlopen.side_effect = [
        urllib.error.HTTPError("https://example.test", 503, "busy", None, None),
        io.BytesIO(json.dumps({"candidates": [reply]}).encode()),
    ]
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    assert llm.call_json("system", {}, {"type": "object"}) == {"ok": True}
    assert urlopen.call_count == 2


def test_long_term_and_buy_use_historical_scores():
    gurgaon = scoring.winter_score(get_listings("Gurgaon")[0], "long_term")
    mumbai_buy = next(
        listing for listing in get_listings("Mumbai")
        if listing["listing_type"] == "buy"
    )
    mumbai = scoring.winter_score(mumbai_buy, "buy")
    assert gurgaon["basis"] == "historical_3yr"
    assert mumbai["basis"] == "historical_3yr"


def test_bad_mode_is_400():
    status, body = post({"stay_type": "weekly", "city": "Gurgaon"})
    assert status == 400 and "error" in body


@pytest.mark.parametrize("body", [[], "not an object", 42, None])
def test_non_object_json_body_is_400(body):
    status, response = post(body)
    assert status == 400
    assert response == {"error": "body must be a JSON object"}


def test_match_score_uses_only_contract_components():
    listing = get_listings("Gurgaon")[0]
    constraints = {"max_rent_inr": 30000, "near_locality": "Cyber City"}
    winter = {"total": 70}
    price = scoring.price_for_stay_type(listing, "1_month")
    budget_fit = max(0, min(100, 100 * (1.5 - price / constraints["max_rent_inr"])))
    hospital = max(0, min(100, 100 * (1 - listing["nearest_hospital_km"] / 10)))
    expected = int(round(0.6 * winter["total"] + 0.2 * budget_fit + 0.2 * hospital))

    assert scoring.match_score(listing, winter, constraints, "1_month") == expected


@pytest.mark.parametrize(
    ("stay_type", "expected_price"),
    [("1_month", 30000), ("long_term", 24000), ("buy", 12500000)],
)
def test_rank_selects_price_for_each_stay_type(stay_type, expected_price):
    listing = {
        "listing_id": "test_001",
        "listing_type": "buy" if stay_type == "buy" else "rent",
        "short_term_rent_inr": 30000,
        "monthly_rent_inr": 24000,
        "sale_price_inr": 12500000,
        "winter_live": {
            "forecast_7d_avg_pm25": 40,
            "past_30d_avg_pm25": 60,
            "forecast_16d_fog_days": 2,
        },
        "winter_historical": {
            "avg_pm25": 70,
            "fog_days_per_winter": 20,
            "avg_winter_rain_mm": 40,
        },
        "nearest_hospital_km": 1,
    }

    result = scoring.rank([listing], {}, stay_type)[0]

    assert result["price_inr"] == expected_price
    assert "rent_for_mode_inr" not in result


def test_1_month_averages_available_live_pm25_values():
    listing = {
        "winter_live": {
            "forecast_7d_avg_pm25": 45,
            "past_30d_avg_pm25": 75,
            "forecast_16d_fog_days": 2.5,
        },
        "winter_historical": {"avg_winter_rain_mm": 40},
    }

    result = scoring.winter_score(listing, "1_month")

    assert result == {
        "total": 75,
        "aqi": 81,
        "fog": 75,
        "rain": 60,
        "basis": "live_forecast",
    }


def test_null_score_inputs_and_price_are_neutral_and_safe():
    listing = {
        "short_term_rent_inr": None,
        "winter_live": {
            "forecast_7d_avg_pm25": None,
            "past_30d_avg_pm25": None,
            "forecast_16d_fog_days": None,
        },
        "winter_historical": {"avg_pm25": None, "fog_days_per_winter": None,
                              "avg_winter_rain_mm": None},
        "nearest_hospital_km": None,
    }

    result = scoring.rank([listing], {}, "1_month")[0]

    assert result["price_inr"] is None
    assert result["winter_score"] == {
        "total": 50,
        "aqi": 50,
        "fog": 50,
        "rain": 50,
        "basis": "live_forecast",
    }
    assert result["match_score"] == 50
    assert scoring.rank([listing], {"max_rent_inr": 1000}, "1_month") == []


def test_buy_parser_asks_purchase_budget_without_rent_default():
    clarify = constraint_parser.parse_with_rules({"stay_type": "buy"})
    ready = constraint_parser.parse_with_rules(
        {"stay_type": "buy", "use_smart_defaults": True}
    )

    assert clarify["questions"][0]["question"] == "What's your maximum purchase budget?"
    assert clarify["constraints"]["max_rent_inr"] is None
    assert ready["status"] == "READY"
    assert ready["constraints"]["max_rent_inr"] is None


def test_tradeoff_formats_buy_price_and_mentions_nearby_pois():
    result = {
        "listing": {
            "listing_id": "mum_001",
            "title": "Test flat",
            "listing_type": "buy",
            "winter_live": {},
            "winter_historical": {"avg_pm25": 70, "fog_days_per_winter": 20},
            "nearest_hospital_km": 1,
            "nearest_hospital_name": "Test Hospital",
            "nearby_pois": {
                "station": {"nearest_name": "Central Station", "nearest_km": 0.8},
                "park": {"nearest_name": "Central Park", "nearest_km": 0.5},
            },
        },
        "price_inr": 15000000,
        "winter_score": {"total": 50},
    }

    summary = tradeoff.template_summary(result, "buy")

    assert "₹1.5 crore" in summary
    assert "station Central Station (0.8 km)" in summary
    assert "park Central Park (0.5 km)" in summary


def test_tradeoff_handles_null_price_and_weather():
    result = {
        "listing": {
            "listing_id": "gur_001",
            "title": "Test flat",
            "listing_type": "rent",
            "winter_live": {
                "forecast_7d_avg_pm25": None,
                "past_30d_avg_pm25": None,
                "forecast_16d_fog_days": None,
            },
            "winter_historical": {},
            "nearby_pois": None,
        },
        "price_inr": None,
        "winter_score": {"total": 50},
    }

    summary = tradeoff.template_summary(result, "1_month")

    assert "Price unavailable" in summary
    assert "air data unavailable" in summary
    assert "fog data unavailable" in summary
