"""Hospitals, stations and parks: spotting them in the user's text and scoring distances.

Done with plain rules, not the LLM, so it can't invent a distance and the same text always means the same thing:
  * in the strict box  -> a must-have distance (max_<place>_km)
  * in either box      -> a place the user cares about, so closer homes rank higher
"""
from __future__ import annotations

import re

# "nearby" without a distance means this many km.
NEARBY_KM = {"hospital": 3.0, "station": 3.0, "park": 1.0}
LABELS = {"hospital": "a hospital", "station": "a metro/train station", "park": "a park"}
ZERO_SCORE_KM = 5.0  # this far or further scores 0; next door scores 100

_WORDS = {
    "hospital": r"\bhospitals?\b|\bclinics?\b",
    "station": r"\bmetro\b|\bstations?\b|\brailways?\b|\btrains?\b",
    "park": r"\bparks?\b|\bgardens?\b|\bjog(?:s|ging)?\b|\bgreenery\b|\bgreen (?:space|area)s?\b",
}
_STATION_WORDS = r"\b(?:metro|railway|train)?\s*station\b|\bmetro\b"
_NUMBER_WORDS = {"half a": "0.5", "a": "1", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
                 "ten": "10", "fifteen": "15", "twenty": "20"}
_DISTANCE = r"(\d+(?:\.\d+)?)\s*-?\s*(kms?|kilomet(?:er|re)s?|m|mtrs?|met(?:er|re)s?|min(?:ute)?s?)\b"
_BY_VEHICLE = r"\bdriv|\bcar\b|\bcab\b|\bauto\b|\bbike\b|\bride\b"
# "Shivaji Park", "Hiranandani Gardens": names of areas, not a wish for a park.
_PARK_NAME = r"\b(?!(?:Near|Nearby|Close|By|A|The|Good|Big|Any|Some|With|And|To|Want|Need)\b)[A-Z][a-z]+ (?:Park|Gardens?)\b"
_NOT_FAR = r"\b(?:no|not|don'?t|can'?t|cannot|shouldn'?t)\b[^,;]{0,20}?\b(?:more|further|farther|far|over|beyond|away)\b"
_NEGATED = r"\b(?:no|not|don'?t|without|avoid)\b|\b(?:far|away) from\b"
_NEAR = r"\bnear(?:by|est)?\b|\bclose\b|\baround\b|\bwalk"


def _clauses(text) -> list[tuple[str, bool]]:
    """Split into short phrases; the flag says whether "and" joins a phrase to the one before."""
    text = re.sub(_PARK_NAME, " ", str(text or "").replace("’", "'")).lower()
    text = re.sub(_NOT_FAR, " ", text)
    for word, number in _NUMBER_WORDS.items():
        text = re.sub(rf"\b{word}(?=\s*-?\s*(?:kms?\b|kilomet|met(?:er|re)|min))", number, text)
    parts = re.split(r"(,|;|\n|\.(?!\d)|\bbut\b|\band\b|&|\+)", text)
    return [(parts[i], i > 0 and parts[i - 1] in ("and", "&", "+")) for i in range(0, len(parts), 2)]


def _places_in(clause: str) -> dict[str, int]:
    if re.search(_NEGATED, clause):
        return {}
    found = {place: re.search(words, clause) for place, words in _WORDS.items()}
    return {place: m.start() for place, m in found.items() if m}


def _distances_in(clause: str) -> list[float]:
    out = []
    for m in re.finditer(_DISTANCE, clause):
        value, unit = float(m.group(1)), m.group(2)
        if unit.startswith("k"):
            km = round(value, 2)
        elif unit.startswith("min"):  # 5 km/h on foot, 20 km/h in city traffic
            km = round(value * (20 if re.search(_BY_VEHICLE, clause) else 5) / 60, 1)
        else:
            km = round(value / 1000, 2)
        if km:
            out.append(km)
    return out


def must_have_km(strict) -> dict[str, float | None]:
    """{place: km} for places in the strict box; km is None when no distance was given."""
    clauses = _clauses(strict)
    found = [_places_in(clause) for clause, _ in clauses]
    kms: list[dict[str, float | None]] = []
    for (clause, _), positions in zip(clauses, found):
        distances = _distances_in(clause)
        in_order = sorted(positions, key=positions.get)
        if len(distances) != len(in_order):  # one distance for all of them, or none
            distances = distances[:1] * len(in_order) or [None] * len(in_order)
        kms.append(dict(zip(in_order, distances)))

    def is_bare(i):  # just a name in a list, e.g. "station" in "hospital, station and park"
        return bool(found[i]) and not re.search(_NEAR, clauses[i][0]) and not _distances_in(clauses[i][0])

    in_list: set[int] = set()  # clauses that took their distance from a neighbour
    # "within 3 km of a hospital, station and park": the distance carries forward.
    for i in range(1, len(clauses)):
        before = [km for km in kms[i - 1].values() if km]
        carries = clauses[i][1] or re.search(r"\b(?:of|from|to)\b", clauses[i - 1][0]) or i - 1 in in_list
        if is_bare(i) and before and carries:
            kms[i] = dict.fromkeys(found[i], before[-1])
            in_list.add(i)
    # "hospital, station and park within 2 km": the distance carries back.
    for i in range(len(clauses) - 2, -1, -1):
        after = [km for km in kms[i + 1].values() if km]
        carries = clauses[i + 1][1] or i + 1 in in_list
        if is_bare(i) and not any(kms[i].values()) and after and carries:
            kms[i] = dict.fromkeys(found[i], after[0])
            in_list.add(i)

    out: dict[str, float | None] = {}
    for group in kms:
        for place, km in group.items():
            if km or place not in out:
                out[place] = km
    return out


def wanted(*texts) -> list[str]:
    """Places mentioned (and not ruled out) in any of the texts."""
    found = {p for text in texts for clause, _ in _clauses(text) for p in _places_in(clause)}
    return [place for place in NEARBY_KM if place in found]


def km_to(listing: dict, place: str) -> float | None:
    km = ((listing.get("nearby_pois") or {}).get(place) or {}).get("nearest_km")
    return listing.get("nearest_hospital_km") if km is None and place == "hospital" else km


def score(listing: dict, place: str) -> float:
    km = km_to(listing, place)
    return 50 if km is None else max(0.0, 100 * (1 - km / ZERO_SCORE_KM))
