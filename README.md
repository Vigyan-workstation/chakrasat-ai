# ChakraSat AI

**Sovereign Multi-Planetary Spatial Intelligence, MagNav GPS-Free Navigation & Dual-AI Workstation**

Built with **Tauri 2.0 (Rust)**, **Svelte 5**, **Tailwind CSS v4**, **Three.js**, and a **Python `uv` spatial/AI sidecar**.

## Features
- **Multi-Planetary 3D Digital Twin**: Interactive 60 FPS WebGL globe seamlessly switching between **Earth**, **Moon**, and **Mars** with tactical mission pins.
- **Live Satellite Data (STAC)**: Queries Microsoft Planetary Computer for live **Copernicus Sentinel-2** (10m Optical/NIR), **Sentinel-1** (Cloud-piercing SAR Radar), and **NASA Landsat-9** imagery.
- **MagNav GPS-Free Navigation Engine**: Real-time 1,000-particle Sequential Monte Carlo filter matching live magnetometer telemetry against crustal magnetic anomaly grids (EMAG2).
- **Local Dual-AI Core**: Designed for on-device **Molmo2 4B** (visual pointing) and **Gemma 4 E2B** (scientific/tactical briefing) via `llama-server`.

## Development
```bash
# 1. Sync Python spatial & AI core
cd python-core && uv sync && cd ..

# 2. Run Tauri desktop workstation
bun run tauri dev
```
