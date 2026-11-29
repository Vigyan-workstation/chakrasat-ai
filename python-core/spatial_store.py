"""
DuckDB Spatial Bookmarks & AOI Watchlist Store for ChakraSat AI v7.0.
Persists named pins, notes, zoom levels, and planetary bodies in ~/.local/share/chakrasat-ai/chakrasat_spatial.duckdb.
"""
import argparse
import json
import uuid
from pathlib import Path
import duckdb

DB_PATH = Path.home() / ".local" / "share" / "chakrasat-ai" / "chakrasat_spatial.duckdb"


def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    con.execute("""
        CREATE TABLE IF NOT EXISTS bookmarks (
            id VARCHAR PRIMARY KEY,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            planet VARCHAR,
            lat DOUBLE,
            lon DOUBLE,
            zoom DOUBLE,
            label VARCHAR,
            notes VARCHAR
        )
    """)
    return con


def save_bookmark(planet: str, lat: float, lon: float, zoom: float, label: str, notes: str = "") -> dict:
    try:
        bid = str(uuid.uuid4())[:8]
        con = get_conn()
        con.execute(
            "INSERT INTO bookmarks (id, planet, lat, lon, zoom, label, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [bid, planet, lat, lon, zoom, label, notes],
        )
        con.close()
        return {"status": "ok", "id": bid, "label": label}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def list_bookmarks() -> dict:
    try:
        con = get_conn()
        rows = con.execute(
            "SELECT id, CAST(created_at AS VARCHAR), planet, lat, lon, zoom, label, notes FROM bookmarks ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
        con.close()
        items = [
            {"id": r[0], "created_at": r[1], "planet": r[2], "lat": r[3], "lon": r[4], "zoom": r[5], "label": r[6], "notes": r[7]}
            for r in rows
        ]
        return {"status": "ok", "bookmarks": items}
    except Exception as e:
        return {"status": "error", "error": str(e), "bookmarks": []}


def delete_bookmark(bid: str) -> dict:
    try:
        con = get_conn()
        con.execute("DELETE FROM bookmarks WHERE id = ?", [bid])
        con.close()
        return {"status": "ok", "deleted": bid}
    except Exception as e:
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--action", choices=["save", "list", "delete"], required=True)
    parser.add_argument("--id", type=str, default="")
    parser.add_argument("--planet", type=str, default="earth")
    parser.add_argument("--lat", type=float, default=0.0)
    parser.add_argument("--lon", type=float, default=0.0)
    parser.add_argument("--zoom", type=float, default=10.0)
    parser.add_argument("--label", type=str, default="Saved Pin")
    parser.add_argument("--notes", type=str, default="")
    args = parser.parse_args()

    if args.action == "save":
        print(json.dumps(save_bookmark(args.planet, args.lat, args.lon, args.zoom, args.label, args.notes)))
    elif args.action == "list":
        print(json.dumps(list_bookmarks()))
    else:
        print(json.dumps(delete_bookmark(args.id)))
