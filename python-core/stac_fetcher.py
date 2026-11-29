"""
STAC Satellite Fetcher for ChakraSat AI.
Queries Microsoft Planetary Computer (Sentinel-1 SAR, Sentinel-2 Optical, Landsat-9)
and NASA/USGS planetary endpoints for Earth, Moon, and Mars.
"""
import argparse
import json
import sys
import pystac_client
import planetary_computer


PLANET_PRESETS = {
    "mumbai_coast": {
        "name": "Mumbai Maritime Corridor (India)",
        "planet": "earth",
        "bbox": [72.70, 18.85, 72.95, 19.10],
        "collection": "sentinel-2-l2a",
        "mission": "Dark Vessel & Coastal Monitoring",
    },
    "malacca_strait": {
        "name": "Strait of Malacca Chokepoint",
        "planet": "earth",
        "bbox": [100.20, 3.80, 100.60, 4.20],
        "collection": "sentinel-1-grd",
        "mission": "SAR Radar Maritime Traffic & Oil Spill Audit",
    },
    "amazon_frontier": {
        "name": "Amazon Basin Deforestation Front",
        "planet": "earth",
        "bbox": [-63.10, -8.80, -62.70, -8.40],
        "collection": "sentinel-2-l2a",
        "mission": "Illegal Logging & Clandestine Airstrip Scan",
    },
}


def search_earth_stac(bbox: list[float], collection: str = "sentinel-2-l2a", max_items: int = 3) -> dict:
    """Query Microsoft Planetary Computer STAC API for live satellite passes."""
    try:
        catalog = pystac_client.Client.open(
            "https://planetarycomputer.microsoft.com/api/stac/v1",
            modifier=planetary_computer.sign_inplace,
            timeout=10,
        )
        query_filter = {"eo:cloud_cover": {"lt": 25}} if "sentinel-2" in collection else {}
        search = catalog.search(
            collections=[collection],
            bbox=bbox,
            max_items=max_items,
            query=query_filter if query_filter else None,
        )
        items = list(search.items())
        results = []
        for item in items:
            # Extract preview thumbnail or visual band URL
            assets = item.assets
            preview_url = None
            if "rendered_preview" in assets:
                preview_url = assets["rendered_preview"].href
            elif "thumbnail" in assets:
                preview_url = assets["thumbnail"].href
            elif "visual" in assets:
                preview_url = assets["visual"].href

            results.append({
                "id": item.id,
                "collection": item.collection_id,
                "datetime": item.datetime.isoformat() if item.datetime else None,
                "cloud_cover": item.properties.get("eo:cloud_cover"),
                "platform": item.properties.get("platform", collection),
                "bbox": item.bbox,
                "preview_url": preview_url,
            })

        return {
            "status": "ok",
            "count": len(results),
            "collection": collection,
            "bbox": bbox,
            "passes": results,
        }
    except Exception as e:
        return {"status": "error", "error": str(e), "passes": []}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preset", type=str, default="mumbai_coast")
    parser.add_argument("--collection", type=str, default=None)
    parser.add_argument("--bbox", type=str, default=None, help="Comma separated min_lon,min_lat,max_lon,max_lat")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    if args.bbox:
        bbox = [float(x) for x in args.bbox.split(",")]
        coll = args.collection or "sentinel-2-l2a"
    else:
        preset = PLANET_PRESETS.get(args.preset, PLANET_PRESETS["mumbai_coast"])
        bbox = preset["bbox"]
        coll = args.collection or preset["collection"]

    out = search_earth_stac(bbox, coll)
    print(json.dumps(out, indent=2))
    if args.test and out["status"] != "ok":
        sys.exit(1)
