"""
Live Orbital TLE Fetcher for ChakraSat AI v6.0.
Fetches real-time Two-Line Element (TLE) orbital parameters from CelesTrak
by category: stations (ISS/Sentinel/Landsat), weather, gps, starlink.
"""
import argparse
import json
import time
from pathlib import Path
import requests

CACHE_DIR = Path.home() / ".local" / "share" / "chakrasat-ai"

TARGETS = {
    "ISS (ZARYA)": 25544,
    "SENTINEL-2A": 40697,
    "SENTINEL-2B": 42063,
    "LANDSAT-9": 49260,
}

CELESTRAK_GROUPS = {
    "weather": ("weather", 25),
    "gps": ("gps-ops", 24),
    "starlink": ("starlink", 35),
    "stations": ("stations", 20),
}

FALLBACK_TLES = [
    {
        "name": "ISS (ZARYA)",
        "norad_id": 25544,
        "line1": "1 25544U 98067A   26332.04031741  .00016717  00000-0  10270-3 0  9995",
        "line2": "2 25544  51.6400 208.9163 0006703 130.5360 325.0288 15.49639368421001",
    },
    {
        "name": "SENTINEL-2A",
        "norad_id": 40697,
        "line1": "1 40697U 15028A   26332.10000000  .00000120  00000-0  51200-4 0  9991",
        "line2": "2 40697  98.5690  42.1234 0001200  90.1234 270.0000 14.30818000501234",
    },
    {
        "name": "SENTINEL-2B",
        "norad_id": 42063,
        "line1": "1 42063U 17013A   26332.10000000  .00000115  00000-0  49800-4 0  9998",
        "line2": "2 42063  98.5685 222.1234 0001180  89.9000 270.2000 14.30818200412345",
    },
    {
        "name": "LANDSAT-9",
        "norad_id": 49260,
        "line1": "1 49260U 21088A   26332.10000000  .00000100  00000-0  45000-4 0  9993",
        "line2": "2 49260  98.2100 185.0000 0001300  90.0000 270.0000 14.57100000280001",
    },
]


def parse_tle_block(text: str, limit: int = 30) -> list[dict]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    out = []
    i = 0
    while i + 2 < len(lines) and len(out) < limit:
        if lines[i + 1].startswith("1 ") and lines[i + 2].startswith("2 "):
            out.append({
                "name": lines[i],
                "norad_id": int(lines[i + 1][2:7].strip() or 0),
                "line1": lines[i + 1],
                "line2": lines[i + 2],
            })
            i += 3
        else:
            i += 1
    return out


def fetch_tles(category: str = "default") -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"tle_cache_{category}.json"
    if cache_file.exists():
        age = time.time() - cache_file.stat().st_mtime
        if age < 21600:
            try:
                cached = json.loads(cache_file.read_text())
                if cached.get("source") == "celestrak_live" and cached.get("satellites"):
                    return cached
            except Exception:
                pass

    results = []
    if category in CELESTRAK_GROUPS:
        grp, limit = CELESTRAK_GROUPS[category]
        try:
            url = f"https://celestrak.org/NORAD/elements/gp.php?GROUP={grp}&FORMAT=TLE"
            resp = requests.get(url, headers={"User-Agent": "ChakraSat/6.0"}, timeout=7)
            resp.raise_for_status()
            results = parse_tle_block(resp.text, limit=limit)
        except Exception:
            results = []
    else:
        for name, catnr in TARGETS.items():
            try:
                url = f"https://celestrak.org/NORAD/elements/gp.php?CATNR={catnr}&FORMAT=TLE"
                resp = requests.get(url, headers={"User-Agent": "ChakraSat/6.0"}, timeout=5)
                resp.raise_for_status()
                parsed = parse_tle_block(resp.text, limit=1)
                if parsed:
                    results.extend(parsed)
            except Exception:
                continue

    if not results:
        return {"status": "ok", "source": "fallback", "category": category, "satellites": FALLBACK_TLES}

    # Backfill missing default targets without caching partial result as full live
    full_live = True
    if category == "default" and len(results) < len(TARGETS):
        full_live = False
        seen = {r["norad_id"] for r in results}
        for fb in FALLBACK_TLES:
            if fb["norad_id"] not in seen:
                results.append(fb)

    payload = {"status": "ok", "source": "celestrak_live" if full_live else "partial_live", "category": category, "satellites": results}
    if full_live:
        try:
            cache_file.write_text(json.dumps(payload, indent=2))
        except Exception:
            pass
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--category", type=str, default="default")
    args = parser.parse_args()
    print(json.dumps(fetch_tles(args.category), indent=2))
