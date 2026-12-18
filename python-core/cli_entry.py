"""Unified CLI entrypoint for the bundled ChakraSat AI Python sidecar."""
from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parent
if str(CORE_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DIR))

ALLOWED_SCRIPTS = {
    "enhancer.py",
    "live_feeds.py",
    "llama_manager.py",
    "map_rag.py",
    "ml_discovery.py",
    "model_vault.py",
    "setup_env.py",
    "spatial_store.py",
    "spectral_scanner.py",
    "stac_fetcher.py",
    "tle_fetcher.py",
}


def main() -> int:
    if len(sys.argv) < 2:
        sys.stderr.write("Usage: chakrasat-core <script.py> [args...]\n")
        return 2

    script_name = Path(sys.argv[1]).name
    if script_name not in ALLOWED_SCRIPTS:
        sys.stderr.write(f"Unsupported script: {script_name}\n")
        return 2

    mod_name = script_name[:-3]
    sys.argv = [script_name, *sys.argv[2:]]
    if hasattr(sys, "_MEIPASS"):
        os.environ.setdefault("CHAKRASAT_BUNDLE_DIR", str(sys._MEIPASS))
    runpy.run_module(mod_name, run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
