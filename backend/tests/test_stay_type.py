import pytest

import handler


@pytest.mark.parametrize(
    ("search_request", "expected_stay_type", "expected_mode"),
    [
        ({"stay_type": "1_month"}, "1_month", "short_term"),
        ({"stay_type": "long_term"}, "long_term", "long_term"),
        ({"mode": "short_term"}, "1_month", "short_term"),
        ({"stay_type": "buy"}, "buy", "long_term"),
    ],
)
def test_search_filters_listings_by_stay_type(
    monkeypatch, search_request, expected_stay_type, expected_mode
):
    monkeypatch.setattr(handler.config, "LISTINGS_SOURCE", "local")
    parser_requests = []
    ranked_listings = []
    ranked_stay_types = []

    def parse(req):
        parser_requests.append(req)
        return {"status": "READY", "constraints": {}}

    def rank(listings, constraints, mode, limit):
        ranked_listings.extend(listings)
        ranked_stay_types.append(mode)
        return []

    monkeypatch.setattr(handler.constraint_parser, "parse", parse)
    monkeypatch.setattr(handler.scoring, "rank", rank)
    monkeypatch.setattr(handler.tradeoff, "add_summaries", lambda *args: None)

    status, body = handler.search({**search_request, "city": "Gurgaon"})

    assert status == 200 and body["status"] == "READY"
    assert parser_requests[0]["mode"] == expected_mode
    assert ranked_stay_types == [expected_stay_type]
    assert ranked_listings
    assert all(expected_stay_type in listing["stay_types"] for listing in ranked_listings)
    assert all(listing["city"] == "Gurgaon" for listing in ranked_listings)
