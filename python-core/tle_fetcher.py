"""
Live Orbital TLE Fetcher for ChakraSat AI.
Fetches real-time Two-Line Element (TLE) orbital parameters from CelesTrak
for ISS, Sentinel-2A/2B, and Landsat-9, with local 6-hour caching.
"""
import json
import time
from pathlib import Path
import requests

CACHE_FILE = Path.home() / ".local" / "share" / "chakrasat-ai" / "tle_cache.json"

TARGETS = {
    "ISS (ZARYA)": 25544,
    "SENTINEL-2A": 40697,
    "SENTINEL-2B": 42063,
    "LANDSAT-9": 49260,
}

# Static fallback TLEs in case of offline network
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
]


def fetch_tles() -> dict:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if CACHE_FILE.exists():
        age = time.time() - CACHE_FILE.stat().st_mtime
        if age < 21600:  # 6 hours cache
            try:
                return json.loads(CACHE_FILE.read_text())
            except Exception:
                pass

    results = []
    for name, catnr in TARGETS.items():
        try:
            url = f"https://celestrak.org/NORAD/elements/gp.php?CATNR={catnr}&FORMAT=TLE"
            resp = requests.get(url, headers={"User-Agent": "ChakraSat/3.0"}, timeout=5)
            resp.raise_for_status()
            lines = [ln.strip() for ln in resp.text.splitlines() if ln.strip()]
            if len(lines) >= 3:
                results.append({
                    "name": lines[0],
                    "norad_id": catnr,
                    "line1": lines[1],
                    "line2": lines[2],
                })
        except Exception:
            continue

    if not results:
        results = FALLBACK_TLES
        source = "fallback"
    else:
        source = "celestrak_live"

    payload = {"status": "ok", "source": source, "satellites": results}
    try:
        CACHE_FILE.write_text(json.dumps(payload, indent=2))
    except Exception:
        pass
    return payload


if __name__ == "__main__":
    print(json.dumps(fetch_tles(), indent=2))
