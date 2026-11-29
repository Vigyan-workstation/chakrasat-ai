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
import datetime
import json
import math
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


def compute_solar_elevation(lat: float, lon: float) -> dict:
    now = datetime.datetime.now(datetime.timezone.utc)
    doy = now.timetuple().tm_yday
    utc_hours = now.hour + now.minute / 60.0 + now.second / 3600.0
    decl = math.radians(23.44) * math.sin(math.radians((360.0 / 365.0) * (doy - 81)))
    solar_time = (utc_hours + lon / 15.0) % 24.0
    ha = math.radians((solar_time - 12.0) * 15.0)
    lat_r = math.radians(lat)
    sin_el = math.sin(lat_r) * math.sin(decl) + math.cos(lat_r) * math.cos(decl) * math.cos(ha)
    el_deg = round(math.degrees(math.asin(max(-1.0, min(1.0, sin_el)))), 1)
    return {
        "solar_elevation_deg": el_deg,
        "local_solar_time": f"{int(solar_time):02d}:{int((solar_time % 1)*60):02d}",
        "daylight": el_deg > 0,
    }


def fetch_pin_env(lat: float, lon: float) -> dict:
    solar = compute_solar_elevation(lat, lon)
    try:
        r = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": round(lat, 4),
                "longitude": round(lon, 4),
                "current": "temperature_2m,cloud_cover,wind_speed_10m,wind_direction_10m",
                "wind_speed_unit": "kn",
            },
            timeout=6,
        )
        r.raise_for_status()
        cur = r.json().get("current", {})
        return {
            "status": "ok",
            "temp_c": cur.get("temperature_2m"),
            "cloud_pct": cur.get("cloud_cover"),
            "wind_kt": cur.get("wind_speed_10m"),
            "wind_dir": cur.get("wind_direction_10m"),
            **solar,
        }
    except Exception as e:
        return {"status": "ok", "weather_error": str(e), **solar}


def fetch_geocode(query: str) -> dict:
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "format": "json", "limit": 5},
            headers={"User-Agent": "ChakraSatAI/7.0 (research@experimentlab.in)"},
            timeout=6,
        )
        r.raise_for_status()
        hits = [
            {
                "label": h.get("display_name", query),
                "short": h.get("display_name", query).split(",")[0],
                "lat": float(h["lat"]),
                "lon": float(h["lon"]),
                "planet": "earth",
            }
            for h in r.json()
        ]
        return {"status": "ok", "results": hits}
    except Exception as e:
        return {"status": "error", "error": str(e), "results": []}


def fetch_horizons(body: str = "499") -> dict:
    # Map planet names to JPL NAIF IDs
    naif_map = {
        "mercury": "199", "venus": "299", "earth": "399", "moon": "301",
        "mars": "499", "ceres": "2000001", "vesta": "2000004",
        "jupiter": "599", "io": "501", "europa": "502", "ganymede": "503",
        "saturn": "699", "titan": "606", "uranus": "799", "neptune": "899",
    }
    cmd_id = naif_map.get(body.lower().strip(), body.strip() or "499")
    now = datetime.datetime.now(datetime.timezone.utc)
    start = now.strftime("%Y-%m-%d %H:%M")
    stop = (now + datetime.timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M")
    try:
        r = requests.get(
            "https://ssd.jpl.nasa.gov/api/horizons.api",
            params={
                "format": "json",
                "COMMAND": f"'{cmd_id}'",
                "OBJ_DATA": "NO",
                "MAKE_EPHEM": "YES",
                "EPHEM_TYPE": "VECTORS",
                "CENTER": "'500@399'",  # Geocentric (relative to Earth)
                "START_TIME": f"'{start}'",
                "STOP_TIME": f"'{stop}'",
                "STEP_SIZE": "'5m'",
                "OUT_UNITS": "'AU-D'",
            },
            timeout=10,
        )
        r.raise_for_status()
        res_txt = r.json().get("result", "")
        import re
        m = re.search(r"RG\s*=\s*([0-9.E+-]+)\s+RR\s*=\s*([0-9.E+-]+)", res_txt)
        dist_au = round(float(m.group(1)), 5) if m else None
        range_rate_au_d = float(m.group(2)) if m else None
        speed_km_s = round(abs(range_rate_au_d) * 149597870.7 / 86400.0, 2) if range_rate_au_d is not None else None
        light_min = round((dist_au * 499.00478) / 60.0, 2) if dist_au is not None else None
        return {
            "status": "ok",
            "body": body,
            "naif_id": cmd_id,
            "earth_dist_au": dist_au,
            "light_time_min": light_min,
            "range_rate_km_s": speed_km_s,
            "timestamp_utc": start,
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--feed", choices=["planes", "earthquakes", "aurora", "eonet", "asteroids", "pin_env", "geocode", "horizons"], required=True)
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
    elif args.feed == "pin_env":
        print(json.dumps(fetch_pin_env(args.lat, args.lon)))
    elif args.feed == "geocode":
        print(json.dumps(fetch_geocode(args.extra)))
    elif args.feed == "horizons":
        print(json.dumps(fetch_horizons(args.extra or "mars")))
