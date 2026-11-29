"""
Maritime & Disaster Spectral Scanner for ChakraSat AI.
Detects individual GPS hotspot clusters for:
  - vessels: Morphological White Top-Hat + Ocean Masking
  - flood: NDWI Water Extent clustering
  - fire: Thermal / Dryness Stress hotspot clustering
"""
import argparse
import base64
import json
import cv2
import numpy as np
import requests
from enhancer import deg2num_float, fetch_tile, num2deg


def extract_clusters(mask_u8: np.ndarray, overlay: np.ndarray, lon_w: float, lat_n: float, lon_e: float, lat_s: float, label_prefix: str, color_bgr: tuple[int, int, int], min_area: float = 12.0, limit: int = 12) -> list[dict]:
    h, w = overlay.shape[:2]
    contours, _ = cv2.findContours(mask_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)
    detections = []
    for c in contours:
        area = cv2.contourArea(c)
        if area >= min_area:
            M = cv2.moments(c)
            if M["m00"] > 0:
                cx = M["m10"] / M["m00"]
                cy = M["m01"] / M["m00"]
                t_lon = lon_w + (cx / w) * (lon_e - lon_w)
                t_lat = lat_n + (cy / h) * (lat_s - lat_n)
                detections.append({
                    "lat": round(t_lat, 5),
                    "lon": round(t_lon, 5),
                    "area_px": round(area, 1),
                    "label": f"{label_prefix} #{len(detections)+1}",
                })
                cv2.circle(overlay, (int(cx), int(cy)), 12, color_bgr, 2)
        if len(detections) >= limit:
            break
    return detections


def run_spectral_scan(lat: float, lon: float, zoom: float, planet: str = "earth", mode: str = "vessels") -> dict:
    try:
        max_z = 15 if planet == "earth" else 6
        z = max(4, min(max_z, int(round(zoom))))
        xf, yf = deg2num_float(lat, lon, z)
        x0 = max(0, min(int(2 ** z) - 2, int(round(xf)) - 1))
        y0 = max(0, min(int(2 ** z) - 2, int(round(yf)) - 1))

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

        detections = []
        overlay = img.copy()
        summary = ""

        if mode == "vessels":
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            b, g, r = cv2.split(img)
            ocean_mask = ((b.astype(np.int16) >= r.astype(np.int16) - 5) & (gray < 140)).astype(np.uint8) * 255
            ocean_mask = cv2.erode(ocean_mask, np.ones((7, 7), np.uint8), iterations=1)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
            tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)
            _, thresh = cv2.threshold(cv2.bitwise_and(tophat, ocean_mask), 26, 255, cv2.THRESH_BINARY)
            overlay = cv2.applyColorMap(cv2.convertScaleAbs(gray, alpha=0.9, beta=12), cv2.COLORMAP_OCEAN)
            detections = extract_clusters(thresh, overlay, lon_w, lat_n, lon_e, lat_s, "Vessel", (0, 60, 255), min_area=2.0, limit=15)
            summary = f"Detected {len(detections)} metallic surface targets over ocean water."

        elif mode == "flood":
            b, g, r = cv2.split(img.astype(np.float32))
            ndwi = (g - r) / (g + r + 1e-5)
            water_mask = (ndwi > 0.04) | ((b > r + 10) & (b > 45))
            overlay[water_mask] = [255, 210, 30]
            pct = round(float(np.mean(water_mask) * 100.0), 1)
            mask_u8 = (water_mask.astype(np.uint8)) * 255
            detections = extract_clusters(mask_u8, overlay, lon_w, lat_n, lon_e, lat_s, "Water Zone", (255, 220, 0), min_area=80.0, limit=10)
            summary = f"Water/Flood coverage: {pct}% across {len(detections)} major hydrological zones."

        elif mode == "fire":
            # Combine live NASA EONET wildfire events with RGB thermal-stress tile scan
            eonet_fires = []
            try:
                er = requests.get(
                    "https://eonet.gsfc.nasa.gov/api/v3/events",
                    params={"category": "wildfires", "status": "open", "limit": 15},
                    timeout=5,
                )
                if er.status_code == 200:
                    for ev in er.json().get("events", []):
                        geoms = ev.get("geometry") or []
                        if geoms and isinstance(geoms[-1].get("coordinates"), list):
                            c = geoms[-1]["coordinates"]
                            if len(c) >= 2:
                                eonet_fires.append({
                                    "lat": round(float(c[1]), 5),
                                    "lon": round(float(c[0]), 5),
                                    "area_px": 100.0,
                                    "label": f"NASA Live Fire: {ev.get('title', 'Wildfire')[:28]}",
                                })
            except Exception:
                pass

            b, g, r = cv2.split(img.astype(np.float32))
            heat_idx = (r - b) / (r + b + 1e-5)
            hot_mask = (heat_idx > 0.20) & (r > 110)
            overlay = cv2.applyColorMap(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLORMAP_INFERNO)
            pct = round(float(np.mean(hot_mask) * 100.0), 1)
            mask_u8 = (hot_mask.astype(np.uint8)) * 255
            tile_hotspots = extract_clusters(mask_u8, overlay, lon_w, lat_n, lon_e, lat_s, "Tile Thermal", (0, 140, 255), min_area=25.0, limit=8)
            detections = eonet_fires + tile_hotspots
            summary = f"{len(eonet_fires)} live NASA EONET wildfires globally + {len(tile_hotspots)} local thermal zones ({pct}%)."

        _, buf = cv2.imencode(".png", overlay)
        out_b64 = "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")

        return {
            "status": "ok",
            "mode": mode,
            "zoom": z,
            "summary": summary,
            "detection_count": len(detections),
            "detections": detections,
            "coordinates": [[lon_w, lat_n], [lon_e, lat_n], [lon_e, lat_s], [lon_w, lat_s]],
            "overlay_b64": out_b64,
        }
    except Exception as e:
        return {"status": "error", "error": str(e), "detections": []}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lat", type=float, default=1.26)
    parser.add_argument("--lon", type=float, default=103.82)
    parser.add_argument("--zoom", type=float, default=13.0)
    parser.add_argument("--planet", type=str, default="earth")
    parser.add_argument("--mode", choices=["vessels", "flood", "fire"], default="vessels")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    res = run_spectral_scan(args.lat, args.lon, args.zoom, args.planet, args.mode)
    if args.test:
        print(json.dumps({k: v for k, v in res.items() if k != "overlay_b64"}, indent=2))
    else:
        print(json.dumps(res))
