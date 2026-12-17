# ChakraSat AI

**Sovereign Multi-Planetary Spatial Intelligence & Local AI Workstation**

Built with **Tauri 2.0 (Rust)**, **Svelte 5**, **MapLibre GL**, **Three.js**, **Tailwind CSS v4**, and a **Python `uv` spatial/AI sidecar**.

## Features
- **Unified 3D Solar System Orrery & 11 Planetary Globes**: Real-time heliocentric orbital telemetry (`astronomy-engine` + JPL Horizons) paired with interactive 3D globes for **Earth, Moon, Mars, Mercury, Venus, Ceres, Vesta, Europa, Ganymede, Io, and Titan**.
- **3D Terrain & Live Satellite Orbits (`3D` / `SAT`)**: Real-time CelesTrak SGP4 orbital propagation (`ISS`, `Sentinel-2A/2B`, `Landsat-9`) over 3D terrain relief.
- **Zoomable 2x Super-Resolution Enhancer (`ENHANCE`)**: Concurrent multi-tile fetching, bilateral denoising, CLAHE contrast balancing, and Lanczos sharpening with an interactive pan/zoom (`0.5x`–`8.0x`) inspector and JPEG export.
- **Precision Spatial Tools**: Recon Pin with elevation/weather/solar dossier, multi-point great-circle distance measurement (`DIST`), `Ctrl+K` global search, DuckDB persistent bookmarks, and **GeoJSON / Markdown** export.
- **Local Sovereign AI (`llama.cpp` + Spatial RAG)**: On-device GGUF inference (`gemma-4-E2B-it-Q4_K_M`) grounded with Nominatim reverse geocoding, Microsoft Planetary Computer Sentinel-2 STAC passes, and OpenAlex scientific literature.
- **Adaptive Hardware Engine (`AUTO / ECO / BAL / ULTRA`) & First-Run Setup Wizard**: Auto-tunes WebGL DPR, FPS, starfield/satellite density, and `llama.cpp` context/threads/GPU offload for any hardware, with 1-click portable `uv` environment setup.

## Download
Pre-built installers for **Windows (x64)**, **macOS (Apple Silicon & Intel)**, and **Linux (AppImage / deb / rpm)** are available on the [GitHub Releases](../../releases) page.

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

## License
Licensed under the **PolyForm Noncommercial License 1.0.0** — free for personal, academic, and noncommercial research use. For commercial licensing, contact `support@experimentlab.in` ([ExperimentLab.in](https://experimentlab.in)).
