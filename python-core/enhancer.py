"""
CORS-Free 2x2 Multi-Tile Satellite Super-Resolution & De-Blurring Enhancer for ChakraSat AI v7.0.
Supports all 11 Solar System bodies (Earth, Moon, Mars, Mercury via XYZ + Venus, Ceres, Vesta,
Europa, Ganymede, Io, Titan via USGS Astrogeology EPSG:4326 WMS), with Esri placeholder detection
and automatic zoom fallback.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import cv2
import numpy as np
import requests

ESRI_PLACEHOLDER_MD5 = "f27d9de7f80c13501f470595e327aa6d"

PLANET_MAX_Z = {
    "earth": 19,
    "moon": 9,
    "mars": 9,
    "mercury": 7,
    "venus": 7,
    "ceres": 6,
    "vesta": 6,
    "europa": 6,
    "ganymede": 6,
    "io": 6,
    "titan": 6,
}

USGS_WMS_LAYERS = {
    "venus": ("/maps/venus/venus_simp_cyl.map", "MAGELLAN_color"),
    "ceres": ("/maps/asteroid_belt/ceres_simp_cyl.map", "Ceres_FC_global"),
    "vesta": ("/maps/asteroid_belt/vesta_simp_cyl.map", "Dawn_HAMO_global"),
    "europa": ("/maps/jupiter/europa_simp_cyl.map", "GALILEO_VOYAGER"),
    "ganymede": ("/maps/jupiter/ganymede_simp_cyl.map", "GALILEO_VOYAGER"),
    "io": ("/maps/jupiter/io_simp_cyl.map", "SSI_VGR_color"),
    "titan": ("/maps/saturn/titan_simp_cyl.map", "CASSINI"),
}


def deg2num_float(lat_deg: float, lon_deg: float, zoom: int) -> tuple[float, float]:
    lat_clamped = max(-85.0511, min(85.0511, lat_deg))
    lat_rad = math.radians(lat_clamped)
    n = 2.0 ** zoom
    xtile = (lon_deg + 180.0) / 360.0 * n
    ytile = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return (xtile, ytile)


def num2deg(xtile: float, ytile: float, zoom: int) -> tuple[float, float]:
    n = 2.0 ** zoom
    lon_deg = xtile / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(math.pi * (1 - 2 * ytile / n)))
    lat_deg = math.degrees(lat_rad)
    return (lat_deg, lon_deg)


def get_tile_url(planet: str, z: int, x: int, y: int) -> str:
    if planet == "moon":
        return f"https://cartocdn-gusc.global.ssl.fastly.net/opmbuilder/api/v1/map/named/opm-moon-basemap-v0-1/all/{z}/{x}/{y}.png"
    if planet == "mars":
        return f"https://cartocdn-gusc.global.ssl.fastly.net/opmbuilder/api/v1/map/named/opm-mars-basemap-v0-2/all/{z}/{x}/{y}.png"
    if planet == "mercury":
        return f"https://cartocdn-gusc.global.ssl.fastly.net/opmbuilder/api/v1/map/named/opm-mercury-basemap-v0-1/all/{z}/{x}/{y}.png"
    if planet in USGS_WMS_LAYERS:
        map_path, layer = USGS_WMS_LAYERS[planet]
        lat_n, lon_w = num2deg(x, y, z)
        lat_s, lon_e = num2deg(x + 1, y + 1, z)
        return (
            f"https://planetarymaps.usgs.gov/cgi-bin/mapserv?map={map_path}"
            f"&SERVICE=WMS&VERSION=1.1.1&REQUEST=GetMap&LAYERS={layer}&STYLES="
            f"&SRS=EPSG:4326&BBOX={lon_w},{lat_s},{lon_e},{lat_n}&WIDTH=256&HEIGHT=256&FORMAT=image/png"
        )
    return f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def compute_sharpness(gray: np.ndarray) -> float:
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def fetch_tile(planet: str, z: int, x: int, y: int) -> np.ndarray | None:
    n = int(2 ** z)
    x_wrapped = x % n
    if y < 0 or y >= n:
        return None
    url = get_tile_url(planet, z, x_wrapped, y)
    try:
        resp = requests.get(url, headers={"User-Agent": "ChakraSatAI/7.0"}, timeout=10)
        if resp.status_code != 200:
            return None
        if planet == "earth" and hashlib.md5(resp.content).hexdigest() == ESRI_PLACEHOLDER_MD5:
            return None
        arr = np.frombuffer(resp.content, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None or img.size == 0:
            return None
        if img.shape[:2] != (256, 256):
            img = cv2.resize(img, (256, 256), interpolation=cv2.INTER_AREA)
        return img
    except requests.RequestException:
        return None


def is_valid_tile(img: np.ndarray | None, planet: str = "earth") -> bool:
    if img is None:
        return False
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    mean_v = float(gray.mean())
    std_v = float(gray.std())
    if std_v < 0.6:
        return False
    if planet == "earth":
        if std_v < 8.5 and 196.0 <= mean_v <= 214.0:
            return False
        if float(np.mean(np.abs(gray.astype(np.int16) - 204) <= 4)) > 0.85:
            return False
    return True


def fetch_valid_grid(lat: float, lon: float, start_z: int, planet: str, grid: int = 2):
    z = start_z
    min_z = 2 if planet != "earth" else 4
    while z >= min_z:
        xf, yf = deg2num_float(lat, lon, z)
        n_tiles = int(2 ** z)
        if grid == 2 and n_tiles >= 2:
            x0 = int(round(xf)) - 1
            y0 = max(0, min(n_tiles - 2, int(round(yf)) - 1))
            coords = [((x0 + dx) % n_tiles, y0 + dy) for dy in (0, 1) for dx in (0, 1)]
            with ThreadPoolExecutor(max_workers=4) as pool:
                tiles = list(pool.map(lambda c: fetch_tile(planet, z, c[0], c[1]), coords))
            if all(is_valid_tile(t, planet) for t in tiles):
                top = np.hstack([tiles[0], tiles[1]])
                bot = np.hstack([tiles[2], tiles[3]])
                img = np.vstack([top, bot])
                lat_n, lon_w = num2deg(x0, y0, z)
                lat_s, lon_e = num2deg(x0 + 2, y0 + 2, z)
                return img, z, x0, y0, lat_n, lon_w, lat_s, lon_e
        else:
            x0 = int(xf) % n_tiles
            y0 = max(0, min(n_tiles - 1, int(yf)))
            t = fetch_tile(planet, z, x0, y0)
            if is_valid_tile(t, planet):
                lat_n, lon_w = num2deg(x0, y0, z)
                lat_s, lon_e = num2deg(x0 + 1, y0 + 1, z)
                return t, z, x0, y0, lat_n, lon_w, lat_s, lon_e
        z -= 1
    if grid == 2:
        return fetch_valid_grid(lat, lon, start_z, planet, grid=1)
    return None


ASTRO_QUERIES = {
    "jupiter": ("jupiter great red spot juno", "NASA/JPL Juno"),
    "saturn": ("saturn cassini", "NASA/JPL Cassini"),
    "uranus": ("uranus voyager", "NASA/JPL Voyager 2"),
    "neptune": ("neptune voyager", "NASA/JPL Voyager 2"),
}


def fetch_astro_body_image(planet: str) -> tuple[np.ndarray, str] | None:
    if planet == "sun":
        for url, label in [
            ("https://sdo.gsfc.nasa.gov/assets/img/latest/latest_1024_0171.jpg", "NASA SDO AIA 171A (Live)"),
            ("https://sdo.gsfc.nasa.gov/assets/img/latest/latest_1024_0193.jpg", "NASA SDO AIA 193A (Live)"),
        ]:
            try:
                r = requests.get(url, headers={"User-Agent": "ChakraSatAI/9.1"}, timeout=10)
                if r.status_code == 200:
                    img = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
                    if img is not None and img.size > 0:
                        return img, label
            except requests.RequestException:
                pass
    q, label = ASTRO_QUERIES.get(planet, (f"{planet} nasa", f"NASA/JPL {planet.title()}"))
    for query_str in (q, planet):
        try:
            r = requests.get(
                "https://images-api.nasa.gov/search",
                params={"q": query_str, "media_type": "image"},
                headers={"User-Agent": "ChakraSatAI/9.1"},
                timeout=10,
            )
            r.raise_for_status()
            items = r.json().get("collection", {}).get("items", [])
            for it in items[:5]:
                links = it.get("links") or []
                href = next((lk.get("href") for lk in links if lk.get("href")), None)
                if href:
                    ir = requests.get(href, headers={"User-Agent": "ChakraSatAI/9.1"}, timeout=10)
                    if ir.status_code == 200:
                        img = cv2.imdecode(np.frombuffer(ir.content, np.uint8), cv2.IMREAD_COLOR)
                        if img is not None and img.size > 0:
                            title = (it.get("data") or [{}])[0].get("title", label)
                            return img, f"{label} - {title[:48]}"
        except requests.RequestException:
            pass
    return None


def enhance_tile_at(lat: float, lon: float, zoom: float, planet: str = "earth", scale: int = 2, grid: int = 2) -> dict:
    try:
        if planet in ("sun", "jupiter", "saturn", "uranus", "neptune"):
            astro = fetch_astro_body_image(planet)
            if astro is None:
                return {"status": "error", "error": f"Unable to fetch NASA/SDO imagery for {planet}"}
            img, source_label = astro
            h, w = img.shape[:2]
            if max(h, w) > 768:
                s = 768.0 / max(h, w)
                img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
            z = 1
            lat_n, lon_w, lat_s, lon_e = 85.0, -180.0, -85.0, 180.0
        else:
            max_z = PLANET_MAX_Z.get(planet, 7)
            target_z = int(round(zoom)) + (1 if planet == "earth" and 12 <= zoom < 19 else 0)
            start_z = max(2, min(max_z, target_z))

            res = fetch_valid_grid(lat, lon, start_z, planet, grid=grid)
            if res is None:
                return {"status": "error", "error": f"No valid satellite imagery available for {planet} at Z{start_z}"}
            img, z, _, _, lat_n, lon_w, lat_s, lon_e = res
            source_label = f"{planet.title()} Mosaic" if planet != "earth" else "Esri World Imagery"

        orig_h, orig_w = img.shape[:2]
        eff_scale = max(1, min(2, scale))
        sharp_before = compute_sharpness(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))

        upscaled = cv2.resize(img, (orig_w * eff_scale, orig_h * eff_scale), interpolation=cv2.INTER_LANCZOS4)
        denoised = cv2.bilateralFilter(upscaled, d=3, sigmaColor=12, sigmaSpace=12)
        lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8))
        contrast_img = cv2.cvtColor(cv2.merge((clahe.apply(l_ch), a_ch, b_ch)), cv2.COLOR_LAB2BGR)
        gaussian = cv2.GaussianBlur(contrast_img, (0, 0), sigmaX=1.0)
        sharpened = cv2.addWeighted(contrast_img, 1.35, gaussian, -0.35, 0)

        comp_gray = cv2.resize(cv2.cvtColor(sharpened, cv2.COLOR_BGR2GRAY), (orig_w, orig_h), interpolation=cv2.INTER_AREA)
        sharp_after = compute_sharpness(comp_gray)

        _, buf = cv2.imencode(".jpg", sharpened, [cv2.IMWRITE_JPEG_QUALITY, 90])
        out_b64 = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")

        return {
            "status": "ok",
            "planet": planet,
            "source_label": source_label,
            "zoom": z,
            "grid": f"{grid}x{grid}",
            "original_dims": f"{orig_w}x{orig_h}",
            "enhanced_dims": f"{orig_w * eff_scale}x{orig_h * eff_scale}",
            "sharpness_before": round(sharp_before, 1),
            "sharpness_after": round(sharp_after, 1),
            "gain_pct": round(((sharp_after - sharp_before) / max(1.0, sharp_before)) * 100.0, 1),
            "coordinates": [[lon_w, lat_n], [lon_e, lat_n], [lon_e, lat_s], [lon_w, lat_s]],
            "enhanced_b64": out_b64,
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lat", type=float, required=True)
    parser.add_argument("--lon", type=float, required=True)
    parser.add_argument("--zoom", type=float, default=12.0)
    parser.add_argument("--planet", type=str, default="earth")
    parser.add_argument("--scale", type=int, default=2)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    res = enhance_tile_at(args.lat, args.lon, args.zoom, args.planet, args.scale)
    if args.test:
        print(json.dumps({k: v for k, v in res.items() if k != "enhanced_b64"}, indent=2))
    else:
        print(json.dumps(res))
