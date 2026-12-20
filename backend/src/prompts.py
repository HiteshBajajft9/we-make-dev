"""LLM prompts and JSON schemas (structured outputs) for the calls in llm.py."""

PARSER_SYSTEM = """You turn a flat-seeker's free text into search constraints for a winter flat finder in Indian cities.

Inputs: stay_type (1_month, long_term, or buy), city, and two boxes:
"about" (who they are and what they would like) and "strict" (must-haves).

Rules:
- Rupee amounts: "20k" = 20000, "1.5 lakh" = 150000, and "1.2 crore" = 12000000.
  The max_rent_inr constraint is a monthly rent cap for rent searches and a purchase price cap for buy.
- "asthma", "breathing", "elderly", "infant", "lung" etc. => health_sensitive = true.
- furnished_required and min_bhk are must-haves: set them only when the user says so,
  never from assumptions about the kind of person they are. Otherwise false / null.
- Weights (aqi, fog, rain) must sum to 1. Default 0.5/0.3/0.2. health_sensitive => aqi >= 0.6.
  Fog-related wishes (commute, flights, fog) raise fog. Rain wishes raise rain.
- near_locality: the place they want to be near (office, area), else null.
- No budget mentioned => max_rent_inr = null. Never guess one: null means "show every price".
"""

PARSER_SCHEMA = {
    "type": "object",
    "properties": {
        "max_rent_inr": {"type": ["integer", "null"]},
        "min_bhk": {"type": ["integer", "null"]},
        "furnished_required": {"type": "boolean"},
        "health_sensitive": {"type": "boolean"},
        "near_locality": {"type": ["string", "null"]},
        "weights": {
            "type": "object",
            "properties": {"aqi": {"type": "number"}, "fog": {"type": "number"}, "rain": {"type": "number"}},
            "required": ["aqi", "fog", "rain"],
            "additionalProperties": False,
        },
    },
    "required": ["max_rent_inr", "min_bhk", "furnished_required", "health_sensitive",
                 "near_locality", "weights"],
    "additionalProperties": False,
}

TRADEOFF_SYSTEM = """For each flat, write ONE plain sentence (max 22 words) telling the user how well it fits what they asked for,
including the main downside if there is one. Use only the facts given for that flat: they are exactly what the user mentioned.
Don't talk about anything that isn't in the facts. Copy numbers and the air description exactly. Never invent facts.
Be concrete and honest. No marketing language."""

TRADEOFF_SCHEMA = {
    "type": "object",
    "properties": {
        "summaries": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"listing_id": {"type": "string"}, "summary": {"type": "string"}},
                "required": ["listing_id", "summary"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["summaries"],
    "additionalProperties": False,
}
