import io
import json
import sys
import urllib.error
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import areas
import config
import constraint_parser
import llm
import places
import scoring
import tradeoff
from handler import lambda_handler
from repository import get_listings

BASE = {"stay_type": "1_month", "city": "Gurgaon",
        "about": "Winter intern near Cyber City, asthmatic, less fog",
        "strict": "Under ₹100k, hospital nearby"}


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


def test_vague_hospital_means_3_km_without_asking():
    status, body = post(BASE)
    assert status == 200 and body["status"] == "READY"
    assert body["constraints"]["max_hospital_km"] == 3
    assert body["constraints"]["health_sensitive"] is True
    assert "Only homes within 3 km of a hospital are shown." in body["notes"]


def test_results_respect_strict():
    status, body = post(BASE)
    assert body["results"]
    for r in body["results"]:
        assert r["price_inr"] <= 100000
        assert r["listing"]["nearest_hospital_km"] <= 3
        assert r["tradeoff_summary"]
    order = [(r["winter_score"]["total"], r["match_score"]) for r in body["results"]]
    assert order == sorted(order, reverse=True)  # best winter first, then best match


@pytest.mark.parametrize("city", ["Gurgaon", "Mumbai"])
@pytest.mark.parametrize(("stay_type", "count"), [("1_month", 15), ("long_term", 25), ("buy", 25)])
def test_no_budget_shows_every_home(city, stay_type, count):
    status, body = post({"stay_type": stay_type, "city": city, "about": "", "strict": "", "flexible": ""})
    assert status == 200 and body["status"] == "READY"
    assert body["constraints"]["max_rent_inr"] is None
    assert len(body["results"]) == count
    assert all(r["tradeoff_summary"] for r in body["results"])


def test_bedrock_timeout_during_parse_falls_back_to_rules(monkeypatch):
    client = Mock()
    client.messages.create.side_effect = TimeoutError("request timed out")
    monkeypatch.setattr(config, "LLM_PROVIDER", "bedrock")
    monkeypatch.setattr(llm, "_get_client", lambda: client)

    status, body = post(BASE)

    assert status == 200 and body["status"] == "READY"
    assert body["constraints"]["max_hospital_km"] == 3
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
        "max_rent_inr": 100000,
        "min_bhk": None,
        "furnished_required": False,
        "max_hospital_km": 3,
        "health_sensitive": True,
        "near_locality": "Cyber City",
        "weights": {"aqi": 0.7, "fog": 0.2, "rain": 0.1},
    }
    parser_response = SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text=json.dumps(parser_result))],
    )
    client = Mock()
    client.messages.create.side_effect = [parser_response, TimeoutError("request timed out")]
    monkeypatch.setattr(config, "LLM_PROVIDER", "bedrock")
    monkeypatch.setattr(llm, "_get_client", lambda: client)

    status, body = post(BASE)

    assert status == 200 and body["status"] == "READY"
    assert len(client.messages.create.call_args_list) == 2
    assert client.messages.create.call_args_list[0].kwargs["max_tokens"] == 600
    assert client.messages.create.call_args_list[1].kwargs["max_tokens"] == 1200
    for result in body["results"]:
        assert result["tradeoff_summary"] == tradeoff.template_summary(result, body["constraints"], "1_month")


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
    status, body = post(BASE)
    assert status == 200 and body["status"] == "READY"
    for result in body["results"]:
        assert result["tradeoff_summary"] == tradeoff.template_summary(result, body["constraints"], "1_month")


def _llm_says(monkeypatch, **overrides):
    constraints = {"max_rent_inr": 30000, "min_bhk": None, "furnished_required": False,
                   "max_hospital_km": None, "health_sensitive": True, "near_locality": None,
                   "weights": {"aqi": 0.6, "fog": 0.3, "rain": 0.1}, **overrides}
    monkeypatch.setattr(config, "LLM_PROVIDER", "bedrock")
    monkeypatch.setattr(llm, "call_json", lambda *a, **k: dict(constraints))


def test_llm_cannot_invent_must_haves(monkeypatch):
    _llm_says(monkeypatch, min_bhk=1, furnished_required=True, max_hospital_km=1)
    constraints = constraint_parser.parse({**BASE, "strict": "Under ₹30k, hospital nearby"})
    assert constraints["max_rent_inr"] == 30000
    assert constraints["max_hospital_km"] == 3
    assert constraints["min_bhk"] is None and constraints["furnished_required"] is False


@pytest.mark.parametrize(("strict", "kept"), [
    ("", False), ("2 bhk, hospital within 3 km", False), ("near Sector 56", False),
    ("under 30k", True), ("not more than fifty thousand", True), ("1.2 crore", True),
    ("max 30,000", True), ("budget is 45000", True), ("₹30k, hospital within 2 km", True),
])
def test_llm_budget_is_kept_only_when_the_text_mentions_money(monkeypatch, strict, kept):
    _llm_says(monkeypatch)
    constraints = constraint_parser.parse({"stay_type": "long_term", "about": "student", "strict": strict})
    assert constraints["max_rent_inr"] == (30000 if kept else None)


def test_ai_writes_the_top_homes_of_both_sort_orders(monkeypatch):
    calls = []
    monkeypatch.setattr(config, "LLM_PROVIDER", "bedrock")
    monkeypatch.setattr(llm, "call_json", lambda system, payload, *a, **k: calls.append(payload) or {
        "summaries": [{"listing_id": f["listing_id"], "summary": "AI"} for f in payload["flats"]]})
    wish = {"wanted_places": ["station"]}
    results = scoring.rank([l for l in get_listings("Mumbai") if l["listing_type"] == "rent"], wish, "long_term")
    tradeoff.add_summaries(results, wish, "long_term")
    top = config.AI_SUMMARY_COUNT
    for order in (results, sorted(results, key=lambda r: -r["match_score"])):
        assert all(r["tradeoff_summary"] == "AI" for r in order[:top])
    assert top <= len(calls[0]["flats"]) <= 2 * top < len(results)
    assert all("hospital" not in f and "air" not in f for f in calls[0]["flats"])  # only what was asked


def test_llm_must_haves_the_user_asked_for_are_kept(monkeypatch):
    _llm_says(monkeypatch, min_bhk=2, furnished_required=True, max_hospital_km=2)
    constraints = constraint_parser.parse(
        {**BASE, "strict": "Furnished, two bedrooms, under ₹30k, hospital within two kilometres"})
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


@pytest.mark.parametrize(("constraints", "shares"), [
    ({}, {"winter": .25, "hospital": .25, "station": .25, "park": .25}),
    ({"max_rent_inr": 20000}, {"budget": .72, "winter": .07, "hospital": .07, "station": .07, "park": .07}),
    ({"wanted_places": ["station"]}, {"station": .79, "winter": .07, "hospital": .07, "park": .07}),
    ({"weather_mentioned": ["air"], "max_rent_inr": 20000},
     {"winter": .395, "budget": .395, "hospital": .07, "station": .07, "park": .07}),
    ({"weather_mentioned": ["fog"], "max_rent_inr": 20000, "wanted_places": ["hospital", "station", "park"]},
     {"winter": .2, "budget": .2, "hospital": .2, "station": .2, "park": .2}),
])
def test_match_score_is_decided_by_what_was_mentioned(constraints, shares):
    listing = {"monthly_rent_inr": 18000, "nearby_pois": {
        "hospital": {"nearest_km": 1}, "station": {"nearest_km": 4}, "park": {"nearest_km": 0}}}
    values = {"winter": 50, "budget": 100, "hospital": 80, "station": 20, "park": 100}
    assert sum(shares.values()) == pytest.approx(1)
    expected = sum(values[name] * share for name, share in shares.items())
    assert scoring.match_score(listing, {"total": 50}, constraints, "long_term") == pytest.approx(expected, abs=0.51)


def test_cheaper_homes_do_not_score_higher_within_budget():
    score = lambda rent: scoring.match_score(  # noqa: E731
        {"monthly_rent_inr": rent}, {"total": 50}, {"max_rent_inr": 30000}, "long_term")
    assert score(10000) == score(30000)


@pytest.mark.parametrize(("text", "expected"), [
    ("less fog", ["fog"]), ("asthmatic", ["air"]), ("clean air, less rain", ["air", "rain"]), ("low AQI", ["air"]),
    ("no smog", ["air", "fog"]), ("good weather", ["air", "fog", "rain"]),
    ("winter intern", []), ("near train station", []), ("under 30k, 2bhk", []),
    ("10 minutes drive to hospital", []), ("don't care about fog", []), ("", []),
])
def test_weather_wishes_are_recognised(text, expected):
    assert constraint_parser.parse_with_rules({"about": text})["weather_mentioned"] == expected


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

    summary = tradeoff.template_summary(result, {}, "buy")

    assert "₹1.5 crore" in summary
    assert "0.8 km to Central Station" in summary
    assert "0.5 km to Central Park" in summary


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

    summary = tradeoff.template_summary(result, {"weather_mentioned": ["air", "fog"]}, "1_month")

    assert "Price unavailable" in summary
    assert "air data unavailable" in summary
    assert "fog data unavailable" in summary


@pytest.mark.parametrize(("strict", "expected"), [
    ("hospital nearby", {"hospital": None}),
    ("Under ₹30k, hospital nearby, metro within 1 km", {"hospital": None, "station": 1}),
    ("hospital and metro within 2 km", {"hospital": 2, "station": 2}),
    ("hospital, station and park within 2 km", {"hospital": 2, "station": 2, "park": 2}),
    ("within 3 km of hospital, station and park", {"hospital": 3, "station": 3, "park": 3}),
    ("hospital within 2 km and metro nearby", {"hospital": 2, "station": None}),
    ("hospital 2km metro 1km", {"hospital": 2, "station": 1}),
    ("hospital within 2 km, park", {"hospital": 2, "park": None}),
    ("2bhk, hospital within two kilometres", {"hospital": 2}),
    ("metro within 500 m", {"station": 0.5}),
    ("12 min walk from metro, park nearby", {"station": 1, "park": None}),
    ("15 minutes drive to hospital", {"hospital": 5}),
    ("not more than 1.5 km from station", {"station": 1.5}),
    ("not far from metro", {"station": None}),
    ("no need for hospital, near metro", {"station": None}),
    ("don't need a metro", {}), ("away from railway station", {}),
    ("covered parking", {}), ("near Shivaji Park", {}), ("", {}), (None, {}),
])
def test_must_have_distances_are_read_from_the_strict_box(strict, expected):
    assert places.must_have_km(strict) == expected


def test_places_filter_only_in_strict_but_count_in_both_boxes():
    in_strict = constraint_parser.parse_with_rules({"strict": "metro nearby, park within 2 km"})
    assert (in_strict["max_hospital_km"], in_strict["max_station_km"], in_strict["max_park_km"]) == (None, 3, 2)
    assert in_strict["wanted_places"] == ["station", "park"]
    flexible = constraint_parser.parse_with_rules({"flexible": "near a metro station"})
    assert flexible["max_station_km"] is None and flexible["wanted_places"] == ["station"]


def test_strict_station_and_park_remove_homes_further_away():
    status, body = post({"stay_type": "long_term", "city": "Gurgaon", "about": "",
                         "strict": "metro within 1.5 km, park within 1 km", "flexible": ""})
    assert status == 200 and 0 < len(body["results"]) < 25
    for r in body["results"]:
        assert r["listing"]["nearby_pois"]["station"]["nearest_km"] <= 1.5
        assert r["listing"]["nearby_pois"]["park"]["nearest_km"] <= 1
    assert body["notes"] == ["Only homes within 1.5 km of a metro/train station and 1 km of a park are shown."]


@pytest.mark.parametrize(("city", "about", "expected"), [
    ("Gurgaon", "Winter intern near DLF Phase 3, asthmatic", "DLF Phase 3"),
    ("Gurgaon", "working in cyber city", "Cyber City"),
    ("Gurgaon", "near sector56", "Sector 56"),
    ("Gurgaon", "near IFFCO Chowk metro station", "IFFCO Chowk"),
    ("Gurgaon", "near dlf phase", "DLF Phase"),
    ("Mumbai", "my college is IIT Bombay", "IIT Bombay"),
    ("Mumbai", "shifting from Powai to Bandra", "Bandra"),
    ("Mumbai", "in Powai, must be near BKC", "BKC"),
    ("Gurgaon", "looking for a home in Gurgaon near the metro", None),
    ("Gurgaon", "not near Sohna Road", None),
    ("Gurgaon", "moving from Delhi", None),
])
def test_named_areas_are_found(city, about, expected):
    constraints = constraint_parser.parse_with_rules({"city": city, "about": about})
    assert (constraints["near_locality"], constraints["max_area_km"], constraints["unknown_area"]) == (expected, None, None)


def test_a_station_in_an_area_name_is_not_a_wish_for_any_station():
    parse = constraint_parser.parse_with_rules
    assert parse({"city": "Mumbai", "about": "near Andheri station"})["wanted_places"] == []
    assert parse({"city": "Mumbai", "about": "near Andheri, metro nearby"})["wanted_places"] == ["station"]


@pytest.mark.parametrize(("strict", "area_km", "hospital_km"), [
    ("near Andheri", 5, None), ("within 3 km of Andheri station", 3, None),
    ("hospital within 2 km near Andheri", 5, 2), ("near Andheri and hospital within 1 km", 5, 1),
])
def test_area_in_the_strict_box_is_a_must_have(strict, area_km, hospital_km):
    constraints = constraint_parser.parse_with_rules({"city": "Mumbai", "strict": strict})
    assert constraints["near_locality"] == "Andheri"
    assert (constraints["max_area_km"], constraints["max_hospital_km"]) == (area_km, hospital_km)


def test_area_distance_filters_and_scores():
    base = {"stay_type": "long_term", "city": "Mumbai"}
    _, body = post({**base, "about": "near Andheri", "strict": ""})
    assert len(body["results"]) == 25  # a wish, so nothing is removed
    by_distance = sorted(body["results"], key=lambda r: r["area_km"])
    assert by_distance[0]["area_km"] < 4 and by_distance[0]["match_score"] > by_distance[-1]["match_score"] + 30
    assert all("from Andheri" in r["tradeoff_summary"] for r in body["results"])

    _, body = post({**base, "about": "", "strict": "within 6 km of Andheri"})
    assert 0 < len(body["results"]) < 25 and all(r["area_km"] <= 6 for r in body["results"])
    assert body["notes"] == ["Only homes within 6 km of Andheri are shown."]


def test_unknown_area_is_reported_and_not_scored():
    _, body = post({"stay_type": "long_term", "city": "Gurgaon", "about": "near Hogwarts for work", "strict": ""})
    assert body["notes"] == ["We couldn't find “Hogwarts” on our Gurgaon map, so it isn't counted."]
    assert len(body["results"]) == 25 and all(r["area_km"] is None for r in body["results"])


def test_area_shares_the_match_score_like_everything_else():
    listing = {"city": "Mumbai", "lat": 19.2, "lng": 72.9, "nearby_pois": {}}
    km = areas.km_from(listing, "Andheri")
    expected = areas.score(km) * (1 - 4 * .07) + 4 * .07 * 50
    assert scoring.match_score(listing, {"total": 50}, {"near_locality": "Andheri"}, "long_term") == round(expected)


def test_old_clients_flexible_text_still_counts():
    assert constraint_parser.parse_with_rules({"about": "", "flexible": "less fog"})["weather_mentioned"] == ["fog"]


def test_summary_only_talks_about_what_was_mentioned():
    listing = next(l for l in get_listings("Gurgaon") if l["listing_type"] == "rent")
    result = {"listing": listing, "price_inr": 20000, "area_km": None}
    text = tradeoff.template_summary(result, {"wanted_places": ["park"], "weather_mentioned": ["rain"]}, "long_term")
    assert "mm of rain" in text and "km to" in text
    assert "fog" not in text and "PM2.5" not in text and listing["nearby_pois"]["hospital"]["nearest_name"] not in text


@pytest.mark.parametrize(("price", "expected"), [
    (9000, "₹9,000/month"), (24100, "₹24,100/month"), (125000, "₹1,25,000/month"), (1250000, "₹12,50,000/month")])
def test_rent_uses_indian_commas(price, expected):
    assert tradeoff._format_price(price, "long_term") == expected
