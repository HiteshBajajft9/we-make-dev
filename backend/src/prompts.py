"""LLM prompts and JSON schemas (structured outputs) for Bedrock calls."""

PARSER_SYSTEM = """You turn a flat-seeker's free text into search constraints for a winter flat finder in Indian cities.

Inputs: mode (short_term = 1-month winter stay, long_term = rent/buy), city, and three boxes:
"about" (context), "strict" (must-haves) and "flexible" (nice-to-haves).

Rules:
- Rupee amounts: "20k" = 20000, "1.5 lakh" = 150000. A budget is monthly rent.
- "asthma", "breathing", "elderly", "infant", "lung" etc. => health_sensitive = true.
- Weights (aqi, fog, rain) must sum to 1. Default 0.5/0.3/0.2. health_sensitive => aqi >= 0.6.
  Fog-related wishes (commute, flights, fog) raise fog. Rain wishes raise rain.
- near_locality: the place they want to be near (office, area), else null.
- Ask clarifying questions ONLY for a missing budget (id "max_rent_inr") or a vague hospital
  requirement with no distance (id "max_hospital_km"). At most 2 questions, each short, each with
  a suggested_default string (e.g. "₹25,000", "3 km").
- If allow_questions is false, return no questions and fill sensible defaults instead
  (hospital nearby => 3 km; missing budget => null).
- status is "CLARIFY" if you return any questions, otherwise "READY".
"""

CONSTRAINTS_SCHEMA = {
    "type": "object",
    "properties": {
        "max_rent_inr": {"type": ["integer", "null"]},
        "min_bhk": {"type": ["integer", "null"]},
        "furnished_required": {"type": "boolean"},
        "max_hospital_km": {"type": ["number", "null"]},
        "health_sensitive": {"type": "boolean"},
        "near_locality": {"type": ["string", "null"]},
        "weights": {
            "type": "object",
            "properties": {"aqi": {"type": "number"}, "fog": {"type": "number"}, "rain": {"type": "number"}},
            "required": ["aqi", "fog", "rain"],
            "additionalProperties": False,
        },
    },
    "required": ["max_rent_inr", "min_bhk", "furnished_required", "max_hospital_km",
                 "health_sensitive", "near_locality", "weights"],
    "additionalProperties": False,
}

PARSER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["CLARIFY", "READY"]},
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "enum": ["max_rent_inr", "max_hospital_km"]},
                    "question": {"type": "string"},
                    "suggested_default": {"type": "string"},
                },
                "required": ["id", "question", "suggested_default"],
                "additionalProperties": False,
            },
        },
        "constraints": CONSTRAINTS_SCHEMA,
    },
    "required": ["status", "questions", "constraints"],
    "additionalProperties": False,
}

TRADEOFF_SYSTEM = """For each ranked flat, write ONE plain sentence (max 25 words) telling the user why it was picked
and the main trade-off, using the numbers given (rent in ₹, PM2.5, fog days, hospital distance).
Be concrete and honest: if air is bad, say so. No marketing language."""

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
