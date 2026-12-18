# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve().parent
PY_CORE = ROOT / "python-core"

datas = []
binaries = []
hiddenimports = [
    "paths",
    "enhancer",
    "live_feeds",
    "llama_manager",
    "map_rag",
    "ml_discovery",
    "model_vault",
    "setup_env",
    "spatial_store",
    "spectral_scanner",
    "stac_fetcher",
    "tle_fetcher",
    "duckdb",
    "pystac_client",
    "huggingface_hub",
    "requests",
    "numpy",
    "PIL",
    "cv2",
    "sklearn",
    "sklearn.metrics.pairwise",
]

for pkg in ("duckdb", "pystac_client", "huggingface_hub", "PIL", "cv2", "sklearn"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

a = Analysis(
    [str(PY_CORE / "cli_entry.py")],
    pathex=[str(PY_CORE)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="chakrasat-core",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="chakrasat-core",
)
