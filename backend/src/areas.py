"""Areas people name ("near Cyber City", "working in Andheri") and how far homes are from them.

areas.json is built once by data-pipeline/scripts/06_build_areas.py; nothing is looked up online.
"""
from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path

import places

NEARBY_KM = 5.0       # "near Andheri" in the strict box without a distance
ZERO_SCORE_KM = 10.0  # this far or further scores 0

_TOKEN = re.compile(r"[a-z]+|\d+[a-z]?(?![a-z0-9])|\d+", re.IGNORECASE)
_ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5"}
_NEAR_WORDS = {"near", "nearby", "around", "beside", "opposite"}
_OTHER_LEADS = {"in", "at", "to", "by", "of", "is"}
_SKIP = {"the", "my", "our", "to", "by", "office", "college", "work", "job"}
# Too general to be an area, whatever the map says.
_GENERIC = {"metro", "station", "park", "hospital", "school", "college", "office", "market", "mall", "road",
            "city", "village", "town", "sector", "phase", "sea", "beach", "home", "work", "gurgaon", "gurugram",
            "none", "best", "ggn", "mumbai", "navi mumbai", "bombay", "india", "delhi", "new delhi", "haryana", "maharashtra"}
_ALIASES = {
    "Gurgaon": {"cyber city": "dlf cyber city", "cybercity": "dlf cyber city", "cyber hub": "dlf cyber city",
                "cyberhub": "dlf cyber city", "airport": "indira gandhi international airport",
                "igi": "indira gandhi international airport", "igi airport": "indira gandhi international airport"},
    "Mumbai": {"bkc": "bandra kurla complex", "airport": "chhatrapati shivaji maharaj international airport",
               "iit": "indian institute of technology bombay", "iit bombay": "indian institute of technology bombay",
               "cst": "chhatrapati shivaji maharaj terminus", "csmt": "chhatrapati shivaji maharaj terminus"},
}
_STATION_AFTER = re.compile(r"\s*\b(?:(?:metro|railway|train)\s+station|metro|station)\b", re.IGNORECASE)


def _key(name: str) -> str:
    tokens = [t.lower() for t in _TOKEN.findall(name)]
    return " ".join(_ROMAN.get(t, t) if i and tokens[i - 1] == "phase" else t for i, t in enumerate(tokens))


@lru_cache
def _index(city: str) -> dict[str, tuple[str, list]]:
    data = json.loads((Path(__file__).parent / "areas.json").read_text(encoding="utf-8")).get(city, {})
    index = {_key(name): (name, points) for name, points in data.items()}
    for alias, target in _ALIASES.get(city, {}).items():
        if alias not in index and target in index:
            index[alias] = index[target]
    return {key: value for key, value in index.items() if key not in _GENERIC}


@lru_cache(maxsize=256)
def lookup(city: str, name: str | None) -> tuple[str, list] | None:
    """(display name, points). Accepts a full name, or a start shared by several ("DLF Phase")."""
    key, index = _key(name or ""), _index(city)
    if not key or key in _GENERIC:
        return None
    if key in index:
        return index[key]
    starts = [value for k, value in index.items() if k.startswith(key + " ")]
    if starts and len(key) >= 4:
        shown = " ".join(starts[0][0].split()[:len(name.split())])
        return shown, [point for _, points in starts for point in points]
    inside = [k for k in index if len(k) >= 5 and f" {k} " in f" {key} "]
    return index[max(inside, key=len)] if inside else None


def find(city: str, text) -> tuple[str, int, int] | None:
    """The area named in a text, as (display name, start, end). "near X" beats "in X"."""
    text, index = str(text or ""), _index(city)
    tokens = list(_TOKEN.finditer(text))
    best = None
    for i, token in enumerate(tokens):
        before = [t.group().lower() for t in tokens[max(0, i - 4):i]]
        gap = text[tokens[i - 1].end():token.start()] if i else ","
        clause = re.split(r"[,;\n]|\.(?!\d)|\bbut\b", text[:token.start()])[-1]
        if re.search(places._NEGATED, re.sub(places._NOT_FAR, " ", clause.lower())):
            continue
        lead = list(before)
        while lead and lead[-1] in _SKIP and lead[-1] not in ("to", "by"):
            lead.pop()
        word = lead[-1] if lead else ""
        if word in _NEAR_WORDS or lead[-2:] in (["close", "to"], ["next", "to"], ["near", "to"], ["near", "by"]) \
                or (word in ("from", "of") and re.search(places._DISTANCE, clause.lower())):
            rank = 0
        elif word in _OTHER_LEADS:
            rank = 1
        elif re.search(r"[,;.\n]", gap) or word in ("and", "or"):
            rank = 2
        else:
            continue
        if best and best[0] <= rank:
            continue
        for j in range(min(len(tokens), i + 7), i, -1):
            match = index.get(_key(text[token.start():tokens[j - 1].end()]))
            if match:
                best = (rank, match[0], token.start(), tokens[j - 1].end())
                break
    return best[1:] if best else None


def without(text: str, start: int, end: int) -> str:
    """The text minus an area name, so "Andheri station" isn't also read as "near any station"."""
    tail = text[end:]
    after = _STATION_AFTER.match(tail)
    return text[:start] + " " + tail[after.end() if after else 0:]


def km_from(listing: dict, name: str | None) -> float | None:
    area = lookup(listing.get("city") or "", name) if name else None
    if not area or listing.get("lat") is None or listing.get("lng") is None:
        return None
    return round(min(_haversine(listing["lat"], listing["lng"], *point) for point in area[1]), 1)


def score(km: float) -> float:
    return max(0.0, 100 * (1 - km / ZERO_SCORE_KM))


def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (float(lat1), float(lng1), lat2, lng2))
    a = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))
