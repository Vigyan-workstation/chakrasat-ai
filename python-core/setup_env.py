"""
First-run environment verification and portable venv bootstrap for ChakraSat AI.
Uses only Python stdlib so it can run on any system Python 3.11+ before dependencies are synced.
"""
import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from paths import get_data_dir, get_models_dir, get_venv_dir

REQUIRED_MODULES = [
    "numpy",
    "duckdb",
    "requests",
    "PIL",
    "cv2",
    "sklearn",
    "pystac_client",
    "huggingface_hub",
]


def _venv_python(venv_dir: Path) -> Path:
    if platform.system() == "Windows":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def _find_uv() -> str | None:
    uv_bin = shutil.which("uv")
    if uv_bin:
        return uv_bin
    candidates = [
        Path.home() / ".local" / "bin" / ("uv.exe" if platform.system() == "Windows" else "uv"),
        Path.home() / ".cargo" / "bin" / ("uv.exe" if platform.system() == "Windows" else "uv"),
        Path("/opt/homebrew/bin/uv"),
        Path("/usr/local/bin/uv"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def _find_llama_bin() -> str | None:
    try:
        from llama_manager import find_llama_binary
        found = find_llama_binary()
        if found:
            return found
    except Exception:
        pass
    is_win = platform.system() == "Windows"
    names = ["llama-server.exe", "llama-server"] if is_win else ["llama-server"]
    for nm in names:
        w = shutil.which(nm)
        if w:
            return w
    for c in [
        Path.home() / ".local" / "bin" / ("llama-server.exe" if is_win else "llama-server"),
        Path("/opt/homebrew/bin/llama-server"),
        Path("/usr/local/bin/llama-server"),
    ]:
        if c.is_file():
            return str(c)
    return None


def check_environment() -> dict:
    core_dir = Path(__file__).resolve().parent
    data_dir = get_data_dir()
    venv_dir = get_venv_dir()
    local_venv_py = _venv_python(core_dir / ".venv")
    data_venv_py = _venv_python(venv_dir)

    missing_modules = [m for m in REQUIRED_MODULES if importlib.util.find_spec(m) is None]
    active_python = sys.executable

    return {
        "status": "ok",
        "python_version": platform.python_version(),
        "active_python": active_python,
        "core_dir": str(core_dir),
        "data_dir": str(data_dir),
        "venv_ready": len(missing_modules) == 0,
        "missing_modules": missing_modules,
        "has_local_venv": local_venv_py.is_file() or data_venv_py.is_file(),
        "uv_available": _find_uv() is not None,
        "llama_server_available": _find_llama_bin() is not None,
        "models_dir": str(get_models_dir()),
    }


def bootstrap_environment() -> dict:
    core_dir = Path(__file__).resolve().parent
    data_dir = get_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    venv_dir = get_venv_dir()
    venv_py = _venv_python(venv_dir)

    uv_bin = _find_uv()
    if uv_bin:
        try:
            env = os.environ.copy()
            env["UV_PROJECT_ENVIRONMENT"] = str(venv_dir)
            res = subprocess.run(
                [uv_bin, "sync", "--project", str(core_dir)],
                env=env,
                capture_output=True,
                text=True,
                timeout=600,
            )
            if res.returncode == 0 and venv_py.is_file():
                return {
                    "status": "ok",
                    "method": "uv",
                    "python": str(venv_py),
                    "message": "Spatial core dependencies synced via uv.",
                }
        except Exception as exc:
            uv_err = str(exc)
        else:
            uv_err = res.stderr.strip() or res.stdout.strip()
    else:
        uv_err = "uv not found"

    # Fallback to stdlib venv + pip
    try:
        if not venv_py.is_file():
            subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True, timeout=120)
        pip_pkgs = [
            "numpy>=1.26.0",
            "pystac-client>=0.8.0",
            "planetary-computer>=1.0.0",
            "requests>=2.31.0",
            "huggingface-hub>=2.5.0",
            "duckdb>=2.0.1",
            "pillow>=13.0.0",
            "opencv-python-headless>=5.1.0.95",
            "qrcode>=8.2",
            "scikit-learn>=1.9.1",
        ]
        subprocess.run([str(venv_py), "-m", "pip", "install", "--upgrade", "pip"], check=True, timeout=120)
        subprocess.run([str(venv_py), "-m", "pip", "install", *pip_pkgs], check=True, timeout=600)
        return {
            "status": "ok",
            "method": "pip",
            "python": str(venv_py),
            "message": f"Spatial core installed via pip ({uv_err}).",
        }
    except Exception as exc:
        return {
            "status": "error",
            "error": f"Bootstrap failed ({uv_err}; pip: {exc})",
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--action", choices=["status", "bootstrap"], default="status")
    args = parser.parse_args()
    if args.action == "bootstrap":
        print(json.dumps(bootstrap_environment(), indent=2))
    else:
        print(json.dumps(check_environment(), indent=2))
