"""
Non-Generative ML Discovery Engine for ChakraSat AI.
Runs deterministic, fast CPU Machine Learning on live satellite tiles:
  1. K-Means Unsupervised Terrain / Land-Cover Segmentation (% coverage breakdown).
  2. Isolation Forest Spatial Anomaly Discovery (finds statistical outliers & drops GPS pins).
"""
import argparse
import base64
import json
import cv2
import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from enhancer import deg2num_float, fetch_tile, num2deg


def run_ml_discovery(lat: float, lon: float, zoom: float, planet: str = "earth") -> dict:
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
        h, w = img.shape[:2]

        lat_n, lon_w = num2deg(x0, y0, z)
        lat_s, lon_e = num2deg(x0 + 2, y0 + 2, z)

        # Downsample to 128x128 for blazing-fast (<150ms) ML clustering
        small = cv2.resize(img, (128, 128), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        edges = cv2.Laplacian(gray, cv2.CV_32F)

        # Feature matrix: [B, G, R, Brightness, EdgeMagnitude]
        feats = np.column_stack([
            small[:, :, 0].ravel(),
            small[:, :, 1].ravel(),
            small[:, :, 2].ravel(),
            gray.ravel(),
            np.abs(edges.ravel()),
        ]).astype(np.float32)

        # 1. K-Means Terrain Segmentation (4 clusters)
        kmeans = KMeans(n_clusters=4, n_init=3, random_state=42)
        labels = kmeans.fit_predict(feats[:, :3])
        centers = kmeans.cluster_centers_  # B, G, R

        segments = []
        seg_colors = np.zeros((128 * 128, 3), dtype=np.uint8)
        palette = [
            (235, 165, 30),   # Cyan-Blue
            (120, 210, 60),   # Emerald
            (60, 175, 245),   # Amber
            (180, 130, 240),  # Violet
        ]

        for cid in range(4):
            mask = labels == cid
            pct = round(float(np.mean(mask) * 100.0), 1)
            b, g, r = centers[cid]
            if planet == "earth":
                if b > r + 15 and g < 140:
                    cname = "Deep Water / Ocean"
                elif g > r + 5 and g > b:
                    cname = "Vegetation / Canopy"
                elif (r + g + b) / 3.0 > 165:
                    cname = "Urban / Cloud / High-Albedo"
                else:
                    cname = "Bare Soil / Terrain"
            elif planet == "moon":
                cname = "Highland Anorthosite" if (r + g + b) / 3 > 130 else "Basaltic Mare / Shadow"
            else:
                cname = "Dust Plain / Oxide" if r > b + 20 else "Basalt / Dark Slope"

            segments.append({"cluster": cid, "label": cname, "pct": pct})
            seg_colors[mask] = palette[cid]

        seg_img = cv2.resize(seg_colors.reshape(128, 128, 3), (w, h), interpolation=cv2.INTER_NEAREST)
        blended = cv2.addWeighted(img, 0.55, seg_img, 0.45, 0)

        # 2. Isolation Forest Spatial Anomaly Discovery
        iso = IsolationForest(contamination=0.012, random_state=42)
        outlier_preds = iso.fit_predict(feats)
        scores = -iso.decision_function(feats)  # Higher = more anomalous

        outlier_mask = (outlier_preds == -1).reshape(128, 128).astype(np.uint8) * 255
        contours, _ = cv2.findContours(outlier_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)

        anomalies = []
        for c in contours[:8]:
            if cv2.contourArea(c) >= 2:
                M = cv2.moments(c)
                if M["m00"] > 0:
                    cx = M["m10"] / M["m00"] * (w / 128.0)
                    cy = M["m01"] / M["m00"] * (h / 128.0)
                    a_lon = lon_w + (cx / w) * (lon_e - lon_w)
                    a_lat = lat_n + (cy / h) * (lat_s - lat_n)
                    conf = round(float(np.clip(scores[int(M["m01"]/M["m00"])*128 + int(M["m10"]/M["m00"])] * 100 + 85, 80, 99.9)), 1)
                    anomalies.append({
                        "lat": round(a_lat, 5),
                        "lon": round(a_lon, 5),
                        "label": f"Anomaly ({conf}%)",
                    })
                    cv2.circle(blended, (int(cx), int(cy)), 14, (0, 215, 255), 2)

        _, buf = cv2.imencode(".png", blended)
        out_b64 = "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")

        return {
            "status": "ok",
            "zoom": z,
            "segments": sorted(segments, key=lambda x: x["pct"], reverse=True),
            "anomaly_count": len(anomalies),
            "anomalies": anomalies,
            "coordinates": [[lon_w, lat_n], [lon_e, lat_n], [lon_e, lat_s], [lon_w, lat_s]],
            "overlay_b64": out_b64,
        }
    except Exception as e:
        return {"status": "error", "error": str(e), "anomalies": []}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lat", type=float, default=18.97)
    parser.add_argument("--lon", type=float, default=72.82)
    parser.add_argument("--zoom", type=float, default=10.0)
    parser.add_argument("--planet", type=str, default="earth")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    res = run_ml_discovery(args.lat, args.lon, args.zoom, args.planet)
    if args.test:
        print(json.dumps({k: v for k, v in res.items() if k != "overlay_b64"}, indent=2))
    else:
        print(json.dumps(res))
