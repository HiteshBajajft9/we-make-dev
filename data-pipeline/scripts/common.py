"""Shared helpers for the data pipeline: paths, city config, cached HTTP, geo math."""
from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
CACHE_DIR = ROOT / "data" / "cache"
for d in (RAW_DIR, PROCESSED_DIR, CACHE_DIR):
    d.mkdir(parents=True, exist_ok=True)

TABLE_NAME = "WinterListings"

# Partition-key values (AGENTS.md §3A). bbox = (south, west, north, east)
CITIES = {
    "Delhi-NCR": {"prefix": "del", "bbox": (28.35, 76.80, 28.90, 77.55), "kaggle_names": ["Delhi"]},
    "Bangalore": {"prefix": "blr", "bbox": (12.80, 77.45, 13.15, 77.80), "kaggle_names": ["Bangalore"]},
}

# Generic UA: don't put personal details in requests to public APIs.
HEADERS = {"User-Agent": "winter-flat-finder-hackathon/0.1"}


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path} ({len(data) if hasattr(data, '__len__') else '?'} items)")


def cached_get(url: str, params: dict | None = None, *, sleep_s: float = 0.5, retries: int = 4) -> dict:
    """GET JSON with an on-disk cache so re-runs never re-hit Open-Meteo/Overpass."""
    key = hashlib.sha1(json.dumps([url, params], sort_keys=True).encode()).hexdigest()
    cache_file = CACHE_DIR / f"{key}.json"
    if cache_file.exists():
        return read_json(cache_file)
    for attempt in range(retries):
        resp = requests.get(url, params=params, headers=HEADERS, timeout=180)
        if resp.status_code == 200:
            data = resp.json()
            cache_file.write_text(json.dumps(data), encoding="utf-8")
            time.sleep(sleep_s)  # be polite to free APIs
            return data
        if resp.status_code in (429, 502, 503, 504):
            wait = 10 * (attempt + 1)
            print(f"  {resp.status_code} from {url}, retrying in {wait}s")
            time.sleep(wait)
            continue
        resp.raise_for_status()
    raise RuntimeError(f"giving up on {url} after {retries} attempts")


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def grid_key(lat: float, lng: float, step: float = 0.1) -> tuple[float, float]:
    """Snap to a ~11 km grid so nearby listings share one Open-Meteo call."""
    return (round(round(lat / step) * step, 2), round(round(lng / step) * step, 2))
