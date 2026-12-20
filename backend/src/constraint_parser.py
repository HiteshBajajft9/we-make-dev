"""Free text -> constraints. Never asks the user anything back: whatever is not mentioned
is simply not filtered on (no budget = every price).

Two engines with the same output shape:
  * parse_with_rules  - regex/keyword parser, no network. Local dev + fallback.
  * parse_with_llm    - Bedrock or Gemini (see llm.py), then checked against the text so
                        it can't add a budget or must-haves nobody asked for.
"""
from __future__ import annotations

import logging
import re

import areas
import config
import places
from prompts import PARSER_SCHEMA, PARSER_SYSTEM

log = logging.getLogger(__name__)

HEALTH_WORDS = ("asthma", "asthmatic", "breath", "lung", "copd", "allerg", "elderly", "senior",
                "infant", "baby", "newborn", "pregnan", "heart")
FOG_WORDS = ("fog", "visibility", "commute", "flight", "drive")
RAIN_PATTERN = r"\brain|\bdry\b|\bdamp"  # not "train" or "laundry"
# Weather or health wishes, by the part of the winter score they are about. Any of them makes the
# winter score one of the things the user asked for; "weather" alone means all three.
WEATHER_PATTERNS = {
    "air": (r"\bsmog|\bpollut|\baqi\b|\bpm ?2\.5|\bair quality|\b(?:clean|fresh|good|better)(?:er)? air|\bdust"
            r"|\bweather|\brespirat|\bbronchi|\bsinus|" + "|".join(HEALTH_WORDS)),
    "fog": r"\bfog|\bsmog|\bvisibility|\bweather",
    "rain": RAIN_PATTERN + r"|\bweather",
}
DONT_CARE = r"(?:don'?t|doesn'?t|not) (?:care|matter|mind|important|an? (?:issue|problem))"


def _to_rupees(num: str, unit: str | None) -> int | None:
    try:
        value = float(num.replace(",", ""))
    except ValueError:
        return None
    unit = (unit or "").lower()
    if unit == "k":
        value *= 1_000
    elif unit in ("lakh", "lac", "l"):
        value *= 100_000
    elif unit in ("crore", "cr"):
        value *= 10_000_000
    value = int(value)
    return value if value >= 3_000 else None


def extract_rupees(text: str) -> int | None:
    t = text.lower()
    units = r"(crore|lakh|lac|cr|k|l)?"
    patterns = [
        rf"(?:under|below|max(?:imum)?|upto|up to|within|budget(?: of| is)?|less than|<)\s*(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*{units}\b",
        rf"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)\s*{units}\b",
        r"\b(\d+(?:\.\d+)?)\s*(crore|lakh|lac|cr|k|l)\b",
    ]
    for p in patterns:
        for m in re.finditer(p, t):
            value = _to_rupees(m.group(1), m.group(2))
            if value:
                return value
    return None


def _boxes(req: dict) -> tuple[str, str]:
    """(about, strict). The site has two boxes; "flexible" from older clients is extra "about" text."""
    about = ", ".join(str(req[box]) for box in ("about", "flexible") if req.get(box))
    return about, str(req.get("strict") or "")


def _near_phrase(text: str) -> str | None:
    """What follows "near", for naming a place we don't have on the map."""
    m = re.search(r"(?<!not )(?<!n't )\bnear(?: to)?\s+([A-Za-z][A-Za-z0-9 .'\-]{2,40}?)"
                  r"(?=,|\.|;|$|\s+(?:and|with|but|for|under|within|because|to|in|below)\b)", " ".join(text.split()), re.IGNORECASE)
    return m.group(1).strip() if m else None


def parse_with_rules(req: dict) -> dict:
    about, strict = _boxes(req)
    everything = f"{about}, {strict}".lower()

    health = any(w in everything for w in HEALTH_WORDS)
    weights = {"aqi": 0.5, "fog": 0.3, "rain": 0.2}
    if health:
        weights = {"aqi": 0.7, "fog": 0.2, "rain": 0.1}
    if any(w in everything for w in FOG_WORDS):
        weights["fog"] += 0.1
    if re.search(RAIN_PATTERN, everything):
        weights["rain"] += 0.1
    total = sum(weights.values())
    weights = {k: round(v / total, 2) for k, v in weights.items()}

    bhk = re.search(r"(\d)\s*-?\s*bhk", everything)

    return _apply_places(req, {
        "max_rent_inr": extract_rupees(strict) or extract_rupees(about),
        "min_bhk": int(bhk.group(1)) if bhk else None,
        "furnished_required": "furnished" in everything and not re.search(r"(un|semi)[- ]?furnished", everything),
        "health_sensitive": health,
        "near_locality": _near_phrase(strict) or _near_phrase(about),
        "weights": weights,
    })


def _mentions_money(text: str) -> bool:
    text = re.sub(r"\d+(?:\.\d+)?\s*-?\s*(?:kms?|kilomet\w*|met(?:er|re)s?|m|min\w*|bhk|bed\w*|rooms?)\b", " ", text)
    return bool(re.search(
        r"₹|\brs\b|\binr\b|rupee|hundred|thousand|lakh|\blac\b|crore|\d\s*(?:k|l|lac|cr)\b|\d[\d,]{3,}"
        r"|(?:under|below|budget|max\w*|up ?to|within|less than|<)\D{0,12}\d", text))


def _apply_places(req: dict, constraints: dict) -> dict:
    """Work out what counts as mentioned in the match score, and the strict box's distances."""
    about, strict = _boxes(req)
    city = req.get("city") or ""
    hint = constraints.get("near_locality")
    constraints.update(near_locality=None, max_area_km=None, unknown_area=None)

    in_strict, in_about = areas.find(city, strict), areas.find(city, about)
    if in_strict:
        name, start, end = in_strict
        constraints["near_locality"] = name
        constraints["max_area_km"] = _strict_area_km(strict, start, end)
        strict = areas.without(strict, start, end)
    if in_about:
        name, start, end = in_about
        constraints["near_locality"] = constraints["near_locality"] or name
        about = areas.without(about, start, end)
    if not constraints["near_locality"] and (hint := _clean_locality(hint)):
        found = areas.lookup(city, hint)
        constraints["near_locality" if found else "unknown_area"] = found[0] if found else hint

    must = places.must_have_km(strict)
    for place, nearby_km in places.NEARBY_KM.items():
        constraints[f"max_{place}_km"] = (must[place] or nearby_km) if place in must else None
    constraints["wanted_places"] = places.wanted(about, strict)
    constraints["weather_mentioned"] = _weather_mentioned(f"{about}, {strict}")
    return constraints


def _strict_area_km(strict: str, start: int, end: int) -> float:
    """"within 3 km of Andheri" -> 3; a distance that belongs to a hospital etc. isn't the area's."""
    before = re.split(r"[,;\n]|\band\b|\bbut\b", strict[:start].lower())[-1]
    after = re.split(r"[,;\n]|\band\b|\bbut\b", strict[end:].lower())[0]
    clause = re.sub(places._STATION_WORDS, " ", before + " | " + after)
    if places._places_in(clause):
        return areas.NEARBY_KM
    return (places._distances_in(clause) or [areas.NEARBY_KM])[0]


def _weather_mentioned(text: str) -> list[str]:
    phrases = [p for p in re.split(r",|;|\n|\bbut\b", text.lower().replace("’", "'")) if not re.search(DONT_CARE, p)]
    return [part for part, pattern in WEATHER_PATTERNS.items() if any(re.search(pattern, p) for p in phrases)]


def _clean_locality(locality) -> str | None:
    """Drop phrases that are a kind of place ("a park", "the metro station"), not an area."""
    if not isinstance(locality, str):
        return None
    name = re.sub(r"^(?:to |a |an |the )+", "", locality.strip(), flags=re.IGNORECASE)
    return None if not name or places._places_in(name.lower()) else name


def _drop_invented_constraints(req: dict, constraints: dict) -> None:
    """LLMs sometimes add limits nobody asked for; keep only what the text mentions."""
    text = ", ".join(_boxes(req)).lower()
    if not _mentions_money(text):
        constraints["max_rent_inr"] = None
    if "furnish" not in text:
        constraints["furnished_required"] = False
    if not re.search(r"bhk|\bbed|\brooms?\b", text):
        constraints["min_bhk"] = None


def parse_with_llm(req: dict) -> dict:
    import llm

    about, strict = _boxes(req)
    payload = {"stay_type": req.get("stay_type"), "city": req.get("city"), "about": about, "strict": strict}
    constraints = llm.call_json(PARSER_SYSTEM, payload, PARSER_SCHEMA, max_tokens=600)
    _drop_invented_constraints(req, constraints)
    return _apply_places(req, constraints)


def parse(req: dict) -> dict:
    if config.LLM_PROVIDER == "bedrock":
        try:
            return parse_with_llm(req)
        except Exception:  # never let the demo die on an LLM hiccup
            log.exception("LLM parse failed; falling back to rules")
    return parse_with_rules(req)
