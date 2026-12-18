"""Shared helpers for the data pipeline: paths, city config, cached HTTP, geo math, stats."""
from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
FACETS_DIR = RAW_DIR / "facets" / "facets"  # ignore facets/__MACOSX/
PROCESSED_DIR = ROOT / "data" / "processed"
CACHE_DIR = ROOT / "data" / "cache"
for d in (PROCESSED_DIR, CACHE_DIR):
    d.mkdir(parents=True, exist_ok=True)

TABLE_NAME = "WinterListings"
ENRICHED_FILE = PROCESSED_DIR / "enriched_listings.json"  # the one committed output

# Partition-key values (AGENTS.md §3A). bbox = (south, west, north, east): listings outside are dropped.
CITIES = {
    "Gurgaon": {"prefix": "gur", "csv": "gurgaon_10k.csv", "bbox": (28.25, 76.85, 28.60, 77.15)},
    # Core Mumbai + Thane + Navi Mumbai. Excludes Karjat / Kalyan-Dombivli and beyond.
    "Mumbai": {"prefix": "mum", "csv": "mumbai.csv", "bbox": (18.88, 72.77, 19.30, 73.13)},
}

# Identifies the app to public APIs; deliberately carries no personal details.
USER_AGENT = "WinterFlatFinder/0.2 (WeMakeDevs x AWS Winter Hacks; data pipeline)"
HEADERS = {"User-Agent": USER_AGENT}
TIMEZONE = "Asia/Kolkata"


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {Path(path).relative_to(ROOT)} ({len(data)} items)")


def _cache_file(*key_parts) -> Path:
    key = hashlib.sha1(json.dumps(key_parts, sort_keys=True).encode()).hexdigest()
    return CACHE_DIR / f"{key}.json"


def cached_get(url: str, params: dict, *, cache_tag: str = "", use_cache: bool = True,
               sleep_s: float = 1.0, retries: int = 4) -> dict:
    """GET JSON with an on-disk cache so re-runs don't re-hit Open-Meteo.

    cache_tag lets callers scope the cache (e.g. today's date for live data).
    """
    cache_file = _cache_file(url, params, cache_tag)
    if use_cache and cache_file.exists():
        return read_json(cache_file)
    for attempt in range(retries):
        try:
            resp = requests.get(url, params=params, headers=HEADERS, timeout=120)
        except (requests.ConnectionError, requests.Timeout) as exc:  # flaky DNS / network
            wait = 15 * (attempt + 1)
            print(f"  network error ({type(exc).__name__}), retrying in {wait}s")
            time.sleep(wait)
            continue
        if resp.status_code == 200:
            data = resp.json()
            cache_file.write_text(json.dumps(data), encoding="utf-8")
            time.sleep(sleep_s)  # be polite to free APIs
            return data
        if resp.status_code in (429, 500, 502, 503, 504):
            wait = 15 * (attempt + 1)
            print(f"  HTTP {resp.status_code} from {url}, retrying in {wait}s")
            time.sleep(wait)
            continue
        raise RuntimeError(f"HTTP {resp.status_code} from {url}: {resp.text[:300]}")
    raise RuntimeError(f"giving up on {url} after {retries} attempts")


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def snap(lat: float, lng: float, step: float) -> tuple[float, float]:
    """Snap a point to a grid so nearby listings share one Open-Meteo call."""
    return (round(round(lat / step) * step, 4), round(round(lng / step) * step, 4))


def mean(values) -> float | None:
    """Mean that skips None (Open-Meteo returns null for missing hours)."""
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def describe(label: str, values) -> str:
    vals = [v for v in values if v is not None]
    if not vals:
        return f"  {label:<28} no data"
    return f"  {label:<28} min {min(vals):>8.1f}   avg {sum(vals) / len(vals):>8.1f}   max {max(vals):>8.1f}   (n={len(vals)})"
