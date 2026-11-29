"""
Live Earth & Space Telemetry Feeds for ChakraSat AI v6.0.
Supports:
  - planes: ADS-B live aircraft via api.adsb.lol (+ OpenSky Network fallback)
  - earthquakes: USGS 2.5+ magnitude GeoJSON
  - aurora: NOAA SWPC Ovation Aurora oval
  - eonet: NASA EONET live disasters (wildfires, volcanoes, severeStorms, seaLakeIce)
  - asteroids: JPL SBDB Near-Earth Object close approaches
"""
import argparse
import json
import requests


def fetch_planes(lat: float, lon: float, radius_nm: int = 200) -> dict:
    aircraft = []
    source = "adsb.lol"
    try:
        r = requests.get(f"https://api.adsb.lol/v2/point/{lat:.4f}/{lon:.4f}/{radius_nm}", timeout=8)
        r.raise_for_status()
        for ac in r.json().get("ac", [])[:80]:
            if ac.get("lat") is None or ac.get("lon") is None:
                continue
            callsign = (ac.get("flight") or ac.get("hex") or "UNKNOWN").strip()
            alt = ac.get("alt_baro") if ac.get("alt_baro") != "ground" else 0
            aircraft.append({
                "callsign": callsign,
                "lat": float(ac["lat"]),
                "lon": float(ac["lon"]),
                "alt_ft": int(alt) if isinstance(alt, (int, float)) else 0,
                "speed_kt": round(float(ac.get("gs") or 0), 1),
                "track": round(float(ac.get("track") or 0), 1),
                "type": ac.get("t") or "AC",
            })
    except Exception:
        source = "opensky"
        try:
            deg = max(1.5, radius_nm / 60.0)
            r = requests.get(
                "https://opensky-network.org/api/states/all",
                params={"lamin": lat - deg, "lomin": lon - deg, "lamax": lat + deg, "lomax": lon + deg},
                timeout=8,
            )
            r.raise_for_status()
            for st in (r.json().get("states") or [])[:80]:
                if st[5] is None or st[6] is None:
                    continue
                aircraft.append({
                    "callsign": (st[1] or st[0] or "AIR").strip(),
                    "lat": float(st[6]),
                    "lon": float(st[5]),
                    "alt_ft": int((st[7] or 0) * 3.28084),
                    "speed_kt": round(float(st[9] or 0) * 1.94384, 1),
                    "track": round(float(st[10] or 0), 1),
                    "type": st[2] or "ADS-B",
                })
        except Exception as e:
            return {"status": "error", "error": str(e), "planes": []}
    return {"status": "ok", "source": source, "count": len(aircraft), "planes": aircraft}


def fetch_earthquakes() -> dict:
    try:
        r = requests.get("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson", timeout=8)
        r.raise_for_status()
        feats = []
        for f in r.json().get("features", [])[:60]:
            coords = f.get("geometry", {}).get("coordinates") or []
            props = f.get("properties", {})
            if len(coords) >= 2:
                feats.append({
                    "lat": float(coords[1]),
                    "lon": float(coords[0]),
                    "depth_km": round(float(coords[2] if len(coords) > 2 else 0), 1),
                    "mag": round(float(props.get("mag") or 0), 1),
                    "place": props.get("place") or "Earthquake",
                })
        return {"status": "ok", "count": len(feats), "earthquakes": feats}
    except Exception as e:
        return {"status": "error", "error": str(e), "earthquakes": []}


def fetch_aurora() -> dict:
    try:
        r = requests.get("https://services.swpc.noaa.gov/json/ovation_aurora_latest.json", timeout=10)
        r.raise_for_status()
        data = r.json()
        pts = []
        # Downsample 360x181 grid cleanly, keeping meaningful aurora probability >= 10
        for lon, lat, prob in data.get("coordinates", [])[::4]:
            if prob >= 10:
                norm_lon = lon - 360 if lon > 180 else lon
                pts.append({"lat": lat, "lon": norm_lon, "prob": prob})
        return {
            "status": "ok",
            "forecast_time": data.get("Forecast Time"),
            "count": len(pts),
            "aurora": pts,
        }
    except Exception as e:
        return {"status": "error", "error": str(e), "aurora": []}


def fetch_eonet(category: str = "wildfires,volcanoes,severeStorms,seaLakeIce") -> dict:
    try:
        events = []
        for cat in [c.strip() for c in category.split(",") if c.strip()]:
            r = requests.get(
                "https://eonet.gsfc.nasa.gov/api/v3/events",
                params={"category": cat, "status": "open", "limit": 10},
                timeout=8,
            )
            if r.status_code != 200:
                continue
            for ev in r.json().get("events", []):
                geoms = ev.get("geometry") or []
                if geoms and isinstance(geoms[-1].get("coordinates"), list):
                    c = geoms[-1]["coordinates"]
                    if len(c) >= 2 and isinstance(c[0], (int, float)):
                        events.append({
                            "lat": round(float(c[1]), 4),
                            "lon": round(float(c[0]), 4),
                            "category": cat,
                            "label": f"[{cat.upper()}] {ev.get('title', 'Event')[:28]}",
                        })
        return {"status": "ok", "count": len(events), "events": events}
    except Exception as e:
        return {"status": "error", "error": str(e), "events": []}


def fetch_asteroids(limit: int = 10) -> dict:
    try:
        r = requests.get(
            "https://ssd-api.jpl.nasa.gov/cad.api",
            params={"limit": limit, "fullname": "true"},
            timeout=8,
        )
        r.raise_for_status()
        j = r.json()
        fields = j.get("fields", [])
        out = []
        for row in j.get("data", []):
            rec = dict(zip(fields, row))
            dist_au = float(rec.get("dist") or 0)
            out.append({
                "name": (rec.get("fullname") or rec.get("des") or "NEO").strip(),
                "date": rec.get("cd"),
                "dist_ld": round(dist_au * 389.17, 2),  # Lunar Distances
                "v_km_s": round(float(rec.get("v_rel") or 0), 2),
                "h_mag": rec.get("h"),
            })
        return {"status": "ok", "count": len(out), "asteroids": out}
    except Exception as e:
        return {"status": "error", "error": str(e), "asteroids": []}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--feed", choices=["planes", "earthquakes", "aurora", "eonet", "asteroids"], required=True)
    parser.add_argument("--lat", type=float, default=18.97)
    parser.add_argument("--lon", type=float, default=72.82)
    parser.add_argument("--extra", type=str, default="")
    args = parser.parse_args()

    if args.feed == "planes":
        print(json.dumps(fetch_planes(args.lat, args.lon)))
    elif args.feed == "earthquakes":
        print(json.dumps(fetch_earthquakes()))
    elif args.feed == "aurora":
        print(json.dumps(fetch_aurora()))
    elif args.feed == "eonet":
        print(json.dumps(fetch_eonet(args.extra or "wildfires,volcanoes,severeStorms,seaLakeIce")))
    elif args.feed == "asteroids":
        print(json.dumps(fetch_asteroids()))
