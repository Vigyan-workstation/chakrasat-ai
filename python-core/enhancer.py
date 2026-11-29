"""
CORS-Free 2x2 Multi-Tile Satellite Super-Resolution & De-Blurring Enhancer for ChakraSat AI v5.
Fetches a 2x2 grid of XYZ satellite tiles centered on (lat, lon, zoom, planet),
stitches them seamlessly, runs 2x/4x Lanczos Super-Resolution + Bilateral Denoise + LAB CLAHE
+ Multi-Scale Unsharp Masking, and returns the enhanced base64 PNG + exact geo bounds.
"""
import argparse
import base64
import json
import math
import cv2
import numpy as np
import requests


def deg2num_float(lat_deg: float, lon_deg: float, zoom: int) -> tuple[float, float]:
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** zoom
    xtile = (lon_deg + 180.0) / 360.0 * n
    ytile = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return (xtile, ytile)


def num2deg(xtile: int, ytile: int, zoom: int) -> tuple[float, float]:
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
    return f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def compute_sharpness(gray: np.ndarray) -> float:
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def fetch_tile(planet: str, z: int, x: int, y: int) -> np.ndarray | None:
    n = int(2 ** z)
    x_wrapped = x % n
    if y < 0 or y >= n:
        return None
    url = get_tile_url(planet, z, x_wrapped, y)
    resp = requests.get(url, headers={"User-Agent": "ChakraSatAI/5.0"}, timeout=10)
    if resp.status_code != 200:
        return None
    arr = np.frombuffer(resp.content, np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def enhance_tile_at(lat: float, lon: float, zoom: float, planet: str = "earth", scale: int = 2, grid: int = 2) -> dict:
    try:
        # Earth Esri World Imagery supports up to Z19; Moon/Mars OpenPlanetaryMap up to Z9
        max_z = 19 if planet == "earth" else 9
        target_z = int(round(zoom)) + (1 if planet == "earth" and 12 <= zoom < 19 else 0)
        z = max(2, min(max_z, target_z))

        # Auto-boost to 4x super-resolution when deeply zoomed into blurry buildings/craters
        eff_scale = 4 if (scale >= 2 and ((planet == "earth" and zoom >= 15) or (planet != "earth" and zoom >= 7))) else scale

        # Probe center tile with automatic zoom fallback (z -> z-1 -> z-2) if high-zoom tile is unavailable
        probe_xf, probe_yf = deg2num_float(lat, lon, z)
        while z > 4 and fetch_tile(planet, z, int(probe_xf), int(probe_yf)) is None:
            z -= 1
            probe_xf, probe_yf = deg2num_float(lat, lon, z)

        xf, yf = deg2num_float(lat, lon, z)

        if grid == 2:
            # Pick 2x2 quadrant closest to crosshair
            x0 = int(round(xf)) - 1
            y0 = int(round(yf)) - 1
            x0 = max(0, min(int(2 ** z) - 2, x0))
            y0 = max(0, min(int(2 ** z) - 2, y0))

            tiles = []
            for dy in (0, 1):
                row = []
                for dx in (0, 1):
                    t = fetch_tile(planet, z, x0 + dx, y0 + dy)
                    if t is None:
                        t = np.zeros((256, 256, 3), dtype=np.uint8)
                    row.append(t)
                tiles.append(np.hstack(row))
            img = np.vstack(tiles)
            lat_n, lon_w = num2deg(x0, y0, z)
            lat_s, lon_e = num2deg(x0 + 2, y0 + 2, z)
        else:
            x0, y0 = int(xf), int(yf)
            img = fetch_tile(planet, z, x0, y0)
            if img is None:
                return {"status": "error", "error": "Failed to decode satellite tile"}
            lat_n, lon_w = num2deg(x0, y0, z)
            lat_s, lon_e = num2deg(x0 + 1, y0 + 1, z)

        orig_h, orig_w = img.shape[:2]
        sharp_before = compute_sharpness(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))

        # 1. Lanczos4 Super-Resolution
        upscaled = cv2.resize(img, (orig_w * eff_scale, orig_h * eff_scale), interpolation=cv2.INTER_LANCZOS4)
        # 2. Bilateral edge-preserving denoise
        denoised = cv2.bilateralFilter(upscaled, d=5, sigmaColor=22, sigmaSpace=22)
        # 3. LAB CLAHE local contrast recovery
        lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.4, tileGridSize=(8, 8))
        contrast_img = cv2.cvtColor(cv2.merge((clahe.apply(l_ch), a_ch, b_ch)), cv2.COLOR_LAB2BGR)
        # 4. Dual-pass Multi-scale Unsharp Masking for deep-zoom building/crater crispness
        gaussian_fine = cv2.GaussianBlur(contrast_img, (0, 0), sigmaX=1.2)
        pass1 = cv2.addWeighted(contrast_img, 1.65, gaussian_fine, -0.65, 0)
        gaussian_coarse = cv2.GaussianBlur(pass1, (0, 0), sigmaX=2.4)
        sharpened = cv2.addWeighted(pass1, 1.35, gaussian_coarse, -0.35, 0)

        sharp_after = compute_sharpness(cv2.cvtColor(sharpened, cv2.COLOR_BGR2GRAY))
        _, buf = cv2.imencode(".png", sharpened)
        out_b64 = "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")

        coords = [
            [lon_w, lat_n],
            [lon_e, lat_n],
            [lon_e, lat_s],
            [lon_w, lat_s],
        ]

        return {
            "status": "ok",
            "zoom": z,
            "grid": f"{grid}x{grid}",
            "original_dims": f"{orig_w}x{orig_h}",
            "enhanced_dims": f"{orig_w * scale}x{orig_h * scale}",
            "sharpness_before": round(sharp_before, 1),
            "sharpness_after": round(sharp_after, 1),
            "gain_pct": round(((sharp_after - sharp_before) / max(sharp_before, 1.0)) * 100.0, 1),
            "coordinates": coords,
            "enhanced_b64": out_b64,
        }
    except Exception as e:
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lat", type=float, default=18.97)
    parser.add_argument("--lon", type=float, default=72.82)
    parser.add_argument("--zoom", type=float, default=10.0)
    parser.add_argument("--planet", type=str, default="earth")
    parser.add_argument("--scale", type=int, default=2)
    parser.add_argument("--grid", type=int, default=2)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    res = enhance_tile_at(args.lat, args.lon, args.zoom, args.planet, args.scale, args.grid)
    if args.test:
        print(json.dumps({k: v for k, v in res.items() if k != "enhanced_b64"}, indent=2))
    else:
        print(json.dumps(res))
