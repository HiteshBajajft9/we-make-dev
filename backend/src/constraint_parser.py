"""Free text -> constraints, with a max-1-round clarification loop (CLARIFY vs READY).

Two engines with the same output shape:
  * parse_with_rules  - regex/keyword parser, no network. Local dev + fallback.
  * parse_with_llm    - Bedrock or Gemini (see llm.py), then checked against the text so the
                        same request always gets the same questions and must-haves.
"""
from __future__ import annotations

import logging
import re

import config
from prompts import PARSER_SCHEMA, PARSER_SYSTEM

log = logging.getLogger(__name__)

SMART_DEFAULTS = {"max_rent_inr": 25000, "max_hospital_km": 3.0}
QUESTIONS = {
    "max_rent_inr": {"id": "max_rent_inr", "question": "What's your maximum monthly rent?",
                     "suggested_default": "₹25,000"},
    "buy_budget": {"id": "max_rent_inr", "question": "What's your maximum purchase budget?",
                   "suggested_default": "e.g. ₹50 lakh"},
    "max_hospital_km": {"id": "max_hospital_km", "question": "How close should the nearest hospital be?",
                        "suggested_default": "3 km"},
}
HEALTH_WORDS = ("asthma", "asthmatic", "breath", "lung", "copd", "allerg", "elderly", "senior",
                "infant", "baby", "newborn", "pregnan", "heart")
FOG_WORDS = ("fog", "visibility", "commute", "flight", "drive")
RAIN_WORDS = ("rain", "dry", "damp")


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


def extract_km(text: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:km|kms|kilomet)", text.lower())
    return float(m.group(1)) if m else None


def _near_locality(text: str, allow_bare: bool = False) -> str | None:
    text = " ".join(str(text or "").split())
    if not text:
        return None
    m = re.search(
        r"\bnear\s+([A-Za-z][A-Za-z0-9 .\-]{2,40}?)(?=,|\.|;|$|\s+and\s|\s+with\s|\s+but\s)",
        text,
        re.IGNORECASE,
    )
    if m:
        return " ".join(m.group(1).split())
    has_bhk = re.search(r"\b\d+\s*-?\s*bhk\b", text, re.IGNORECASE)
    has_furnishing = re.search(r"\b(?:unfurnished|semi[- ]?furnished|furnished)\b", text, re.IGNORECASE)
    has_hospital_proximity = (
        re.search(r"\bhospital\b", text, re.IGNORECASE)
        and re.search(r"\b(?:nearby|near|within|close)\b", text, re.IGNORECASE)
    )
    if (
        allow_bare
        and not (has_bhk or has_furnishing or has_hospital_proximity)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .-]*[A-Za-z0-9]", text)
        and len(text) <= 40
    ):
        return text
    return None


def _request_stay_type(req: dict) -> str | None:
    stay_type = req.get("stay_type")
    if stay_type is None:
        mode = req.get("mode")
        return "1_month" if mode == "short_term" else mode
    return stay_type


def _apply_answers(
    constraints: dict, answers: dict | None, use_defaults: bool, stay_type: str | None
) -> dict:
    answers = answers or {}
    if constraints.get("max_rent_inr") is None:
        amount = extract_rupees(f"budget {answers.get('max_rent_inr', '')}")
        if amount is not None:
            constraints["max_rent_inr"] = amount
        elif stay_type != "buy" and (use_defaults or "max_rent_inr" in answers):
            constraints["max_rent_inr"] = SMART_DEFAULTS["max_rent_inr"]
        else:
            constraints["max_rent_inr"] = None
    if constraints.get("_hospital_vague") or "max_hospital_km" in answers:
        km = extract_km(str(answers.get("max_hospital_km", ""))) or _first_number(answers.get("max_hospital_km"))
        constraints["max_hospital_km"] = km or SMART_DEFAULTS["max_hospital_km"]
    constraints.pop("_hospital_vague", None)
    return constraints


def _first_number(value) -> float | None:
    m = re.search(r"\d+(?:\.\d+)?", str(value or ""))
    return float(m.group(0)) if m else None


def parse_with_rules(req: dict) -> dict:
    about, strict, flexible = req.get("about", ""), req.get("strict", ""), req.get("flexible", "")
    everything = f"{about} {strict} {flexible}".lower()
    strict_l = strict.lower()

    health = any(w in everything for w in HEALTH_WORDS)
    weights = {"aqi": 0.5, "fog": 0.3, "rain": 0.2}
    if health:
        weights = {"aqi": 0.7, "fog": 0.2, "rain": 0.1}
    if any(w in everything for w in FOG_WORDS):
        weights["fog"] += 0.1
    if any(w in everything for w in RAIN_WORDS):
        weights["rain"] += 0.1
    total = sum(weights.values())
    weights = {k: round(v / total, 2) for k, v in weights.items()}

    bhk = re.search(r"(\d)\s*-?\s*bhk", strict_l)
    hospital_strict = "hospital" in strict_l
    hospital_km = extract_km(strict) if hospital_strict else None

    constraints = {
        "max_rent_inr": extract_rupees(strict) or extract_rupees(about),
        "min_bhk": int(bhk.group(1)) if bhk else None,
        "furnished_required": "furnished" in strict_l and not re.search(r"(un|semi)[- ]?furnished", strict_l),
        "max_hospital_km": hospital_km,
        "health_sensitive": health,
        "near_locality": _near_locality(about, allow_bare=True) or _near_locality(strict),
        "weights": weights,
        "_hospital_vague": hospital_strict and hospital_km is None,
    }

    return _finish(req, constraints, _questions_for(req, constraints))


def _questions_for(req: dict, constraints: dict) -> list[dict]:
    questions = []
    if constraints["max_rent_inr"] is None:
        questions.append(
            QUESTIONS["buy_budget"] if _request_stay_type(req) == "buy"
            else QUESTIONS["max_rent_inr"]
        )
    if constraints["_hospital_vague"]:
        questions.append(QUESTIONS["max_hospital_km"])
    return questions


def _drop_invented_constraints(req: dict, constraints: dict) -> None:
    """LLMs sometimes add must-haves nobody asked for; keep only what the text mentions."""
    strict = str(req.get("strict") or "").lower()
    text = f"{req.get('about') or ''} {strict}".lower()
    if "furnish" not in text:
        constraints["furnished_required"] = False
    if not re.search(r"bhk|\bbed|\brooms?\b", text):
        constraints["min_bhk"] = None
    if not re.search(r"hospital|clinic|medical", text):
        constraints["max_hospital_km"] = None
    has_distance = re.search(r"\bkms?\b|\dkm|kilomet|met(?:er|re)|minute|\bmins?\b|\bwalk", strict)
    constraints["_hospital_vague"] = "hospital" in strict and (
        not has_distance or constraints["max_hospital_km"] is None
    )
    if constraints["_hospital_vague"]:
        constraints["max_hospital_km"] = None  # ask, or use the answer / smart default


def parse_with_llm(req: dict) -> dict:
    import llm

    answers = req.get("clarification_answers")
    allow_questions = not (answers is not None or req.get("use_smart_defaults"))
    payload = {k: req.get(k) for k in ("mode", "stay_type", "city", "about", "strict", "flexible")}
    payload["allow_questions"] = allow_questions
    if answers is not None:
        payload["clarification_answers"] = answers
    out = llm.call_json(PARSER_SYSTEM, payload, PARSER_SCHEMA, max_tokens=600)
    constraints = out["constraints"]
    _drop_invented_constraints(req, constraints)
    return _finish(req, constraints, _questions_for(req, constraints))


def _finish(req: dict, constraints: dict, questions: list[dict]) -> dict:
    answered = req.get("clarification_answers") is not None or bool(req.get("use_smart_defaults"))
    if questions and not answered:
        public = {k: v for k, v in constraints.items() if not k.startswith("_")}
        return {"status": "CLARIFY", "questions": questions, "constraints": public}
    constraints = _apply_answers(
        constraints,
        req.get("clarification_answers"),
        bool(req.get("use_smart_defaults")),
        _request_stay_type(req),
    )
    return {"status": "READY", "constraints": constraints}


def parse(req: dict) -> dict:
    if config.LLM_PROVIDER == "bedrock":
        try:
            return parse_with_llm(req)
        except Exception:  # never let the demo die on an LLM hiccup
            log.exception("LLM parse failed; falling back to rules")
    return parse_with_rules(req)
