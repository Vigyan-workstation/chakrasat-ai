# ChakraSat AI

**Sovereign Multi-Planetary Spatial Intelligence, Live Telemetry & Local AI Workstation**

Built with **Tauri 2.0 (Rust)**, **Svelte 5**, **MapLibre GL**, **Three.js**, **Tailwind CSS v4**, and a **Python `uv` spatial/AI sidecar**.

## Features
- **Unified 3D Solar System Orrery & 16-Body Coverage**: Real-time heliocentric orbital telemetry (`astronomy-engine` + JPL Horizons) paired with interactive 3D globes for **Earth, Moon, Mars, Mercury, Venus, Ceres, Vesta, Europa, Ganymede, Io, and Titan**, plus NASA/SDO imagery enhancement for the **Sun, Jupiter, Saturn, Uranus, and Neptune**.
- **Zoomable 2x Super-Resolution Enhancer**: Concurrent multi-tile fetching, bilateral denoising, CLAHE contrast balancing, and Lanczos sharpening with an interactive pan/zoom (`0.5x`–`8.0x`) inspector and JPEG export.
- **Live Earth Telemetry (`LIVE ▾`)**: Real-time ADS-B aircraft (`adsb.lol`), USGS Earthquakes, NOAA SWPC Aurora Oval, NASA EONET disasters (wildfires, volcanoes, storms, sea ice), CelesTrak satellite constellations (SGP4), and JPL Near-Earth Asteroids.
- **Spectral & ML Analysis (`SCAN ▾`)**: Ocean vessel detection, fire/thermal hotspot mapping, water/flood extent classification, and unsupervised K-Means anomaly discovery.
- **Local Sovereign AI (`llama.cpp` + RAG)**: On-device GGUF inference (`gemma-4-E2B-it-Q4_K_M`) grounded with Nominatim reverse geocoding, Microsoft Planetary Computer Sentinel-2 STAC passes, OpenAlex scientific literature, and DuckDB spatial query logging.

## Development
```bash
# 1. Install frontend dependencies
bun install

# 2. Sync Python spatial & AI core
cd python-core && uv sync && cd ..

# 3. Run Tauri desktop workstation
bun run tauri dev

# 4. Build release binary
bun run tauri build
```
