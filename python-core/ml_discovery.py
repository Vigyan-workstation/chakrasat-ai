"""
Non-Generative ML Discovery Engine for ChakraSat AI v7.0.
Runs deterministic CPU Machine Learning on validated multi-planetary tiles:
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
from enhancer import PLANET_MAX_Z, fetch_valid_grid, num2deg


def run_ml_discovery(lat: float, lon: float, zoom: float, planet: str = "earth") -> dict:
    try:
        max_z = min(15, PLANET_MAX_Z.get(planet, 6)) if planet == "earth" else PLANET_MAX_Z.get(planet, 6)
        start_z = max(2, min(max_z, int(round(zoom))))
        res = fetch_valid_grid(lat, lon, start_z, planet, grid=2)
        if res is None:
            return {"status": "error", "error": f"No valid tiles for {planet} ML discovery", "anomalies": []}
        img, z, x0, y0, lat_n, lon_w, lat_s, lon_e = res
        h, w = img.shape[:2]

        small = cv2.resize(img, (128, 128), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        edges = cv2.Laplacian(gray, cv2.CV_32F)

        feats = np.column_stack([
            small[:, :, 0].ravel(),
            small[:, :, 1].ravel(),
            small[:, :, 2].ravel(),
            gray.ravel(),
            np.abs(edges.ravel()),
        ]).astype(np.float32)

        kmeans = KMeans(n_clusters=4, n_init=3, random_state=42)
        labels = kmeans.fit_predict(feats[:, :3])
        centers = kmeans.cluster_centers_

        segments = []
        seg_colors = np.zeros((128 * 128, 3), dtype=np.uint8)
        palette = [
            (235, 165, 30),
            (120, 210, 60),
            (60, 175, 245),
            (180, 130, 240),
        ]

        seen_names: dict[str, int] = {}
        for cid in range(4):
            mask = labels == cid
            pct = round(float(np.mean(mask) * 100.0), 1)
            b, g, r = centers[cid]
            lum = (r + g + b) / 3.0
            if planet == "earth":
                if b > r + 15 and g < 140:
                    cname = "Deep Water / Ocean"
                elif g > r + 5 and g > b:
                    cname = "Vegetation / Canopy"
                elif lum > 165:
                    cname = "Urban / Cloud / High-Albedo"
                else:
                    cname = "Bare Soil / Terrain"
            elif planet in ("moon", "mercury", "ceres", "vesta", "ganymede"):
                cname = "Bright Ejecta / Highlands" if lum > 130 else "Dark Mare / Basin"
            elif planet in ("mars", "venus", "io", "titan"):
                cname = "Bright Oxide / Plains" if r > b + 15 else "Dark Basalt / Lowlands"
            else:
                cname = "Icy Crust / Ridges" if lum > 135 else "Fractured Lineae"

            seen_names[cname] = seen_names.get(cname, 0) + 1
            if seen_names[cname] > 1:
                cname = f"{cname} ({seen_names[cname]})"

            segments.append({"cluster": cid, "label": cname, "pct": pct})
            seg_colors[mask] = palette[cid]

        seg_img = cv2.resize(seg_colors.reshape(128, 128, 3), (w, h), interpolation=cv2.INTER_NEAREST)
        blended = cv2.addWeighted(img, 0.58, seg_img, 0.42, 0)

        iso = IsolationForest(contamination=0.012, random_state=42)
        outlier_preds = iso.fit_predict(feats)
        scores = -iso.decision_function(feats)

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
                    a_lat, a_lon = num2deg(x0 + (cx / 256.0), y0 + (cy / 256.0), z)
                    iy = min(127, int(M["m01"] / M["m00"]))
                    ix = min(127, int(M["m10"] / M["m00"]))
                    conf = round(float(np.clip(scores[iy * 128 + ix] * 100 + 85, 80, 99.9)), 1)
                    anomalies.append({
                        "lat": round(a_lat, 5),
                        "lon": round(a_lon, 5),
                        "label": f"Anomaly ({conf}%)",
                    })
                    cv2.circle(blended, (int(cx), int(cy)), 14, (0, 215, 255), 2)

        _, buf = cv2.imencode(".jpg", blended, [cv2.IMWRITE_JPEG_QUALITY, 90])
        out_b64 = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("utf-8")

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
