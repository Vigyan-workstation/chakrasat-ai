"""
CORS-Free 2x2 Multi-Tile Satellite Super-Resolution & De-Blurring Enhancer for ChakraSat AI v5.6.
Fetches a 2x2 grid of XYZ satellite tiles centered on (lat, lon, zoom, planet),
detects blank/placeholder tiles with automatic zoom fallback, runs 2x Lanczos Super-Resolution
+ light Bilateral Denoise + LAB CLAHE + crisp single-pass Unsharp Masking,
and returns JPEG base64 + exact geo bounds.
"""
import argparse
import base64
import hashlib
import json
import math
import cv2
import numpy as np
import requests

ESRI_PLACEHOLDER_MD5 = "f27d9de7f80c13501f470595e327aa6d"


def deg2num_float(lat_deg: float, lon_deg: float, zoom: int) -> tuple[float, float]:
    lat_rad = math.radians(lat_deg)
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
        resp = requests.get(url, headers={"User-Agent": "ChakraSatAI/6.0"}, timeout=8)
        if resp.status_code != 200:
            return None
        if hashlib.md5(resp.content).hexdigest() == ESRI_PLACEHOLDER_MD5:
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


def is_valid_tile(img: np.ndarray | None) -> bool:
    if img is None:
        return False
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    mean_v = float(gray.mean())
    std_v = float(gray.std())
    if std_v < 3.0:
        return False
    # Catch Esri "Map data not yet available" grey placeholder even if re-encoded
    if std_v < 8.5 and 196.0 <= mean_v <= 214.0:
        return False
    if float(np.mean(np.abs(gray.astype(np.int16) - 204) <= 4)) > 0.85:
        return False
    return True


def enhance_tile_at(lat: float, lon: float, zoom: float, planet: str = "earth", scale: int = 2, grid: int = 2) -> dict:
    try:
        max_z = 19 if planet == "earth" else 9
        target_z = int(round(zoom)) + (1 if planet == "earth" and 12 <= zoom < 19 else 0)
        z = max(2, min(max_z, target_z))

        img = None
        lat_n = lon_w = lat_s = lon_e = 0.0

        while z >= 4:
            xf, yf = deg2num_float(lat, lon, z)
            n_tiles = int(2 ** z)
            if grid == 2:
                x0 = int(round(xf)) - 1
                y0 = max(0, min(n_tiles - 2, int(round(yf)) - 1))
                rows = []
                valid_grid = True
                for dy in (0, 1):
                    row = []
                    for dx in (0, 1):
                        t = fetch_tile(planet, z, (x0 + dx) % n_tiles, y0 + dy)
                        if not is_valid_tile(t):
                            valid_grid = False
                            break
                        row.append(t)
                    if not valid_grid:
                        break
                    rows.append(np.hstack(row))
                if valid_grid:
                    img = np.vstack(rows)
                    lat_n, lon_w = num2deg(x0, y0, z)
                    lat_s, lon_e = num2deg(x0 + 2, y0 + 2, z)
                    break
            else:
                x0 = int(xf) % n_tiles
                y0 = max(0, min(n_tiles - 1, int(yf)))
                t = fetch_tile(planet, z, x0, y0)
                if is_valid_tile(t):
                    img = t
                    lat_n, lon_w = num2deg(x0, y0, z)
                    lat_s, lon_e = num2deg(x0 + 1, y0 + 1, z)
                    break
            z -= 1

        if img is None:
            return {"status": "error", "error": "No valid non-placeholder satellite imagery available"}

        orig_h, orig_w = img.shape[:2]
        eff_scale = max(1, min(2, scale))
        sharp_before = compute_sharpness(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))

        # 1. Crisp 2x Lanczos4 Super-Resolution
        upscaled = cv2.resize(img, (orig_w * eff_scale, orig_h * eff_scale), interpolation=cv2.INTER_LANCZOS4)
        # 2. Light edge-preserving denoise (no heavy blur)
        denoised = cv2.bilateralFilter(upscaled, d=3, sigmaColor=12, sigmaSpace=12)
        # 3. Moderate LAB CLAHE local contrast recovery (zero JPEG haloing)
        lab = cv2.cvtColor(denoised, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8))
        contrast_img = cv2.cvtColor(cv2.merge((clahe.apply(l_ch), a_ch, b_ch)), cv2.COLOR_LAB2BGR)
        # 4. Crisp single-pass Unsharp Masking
        gaussian = cv2.GaussianBlur(contrast_img, (0, 0), sigmaX=1.0)
        sharpened = cv2.addWeighted(contrast_img, 1.35, gaussian, -0.35, 0)

        # Measure comparable sharpness at native resolution
        comp_gray = cv2.resize(cv2.cvtColor(sharpened, cv2.COLOR_BGR2GRAY), (orig_w, orig_h), interpolation=cv2.INTER_AREA)
        sharp_after = compute_sharpness(comp_gray)

        _, buf = cv2.imencode(".jpg", sharpened, [cv2.IMWRITE_JPEG_QUALITY, 90])
        out_b64 = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")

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
            "enhanced_dims": f"{orig_w * eff_scale}x{orig_h * eff_scale}",
            "sharpness_before": round(sharp_before, 1),
            "sharpness_after": round(sharp_after, 1),
            "gain_pct": round(((sharp_after - sharp_before) / max(1.0, sharp_before)) * 100.0, 1),
            "coordinates": coords,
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
