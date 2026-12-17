"""
Cross-platform data, model, and venv path resolution for ChakraSat AI.
Respects CHAKRASAT_DATA_DIR when provided by the Tauri host, otherwise uses
OS-native application data directories.
"""
import os
import platform
from pathlib import Path


def get_data_dir() -> Path:
    env_dir = os.environ.get("CHAKRASAT_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    sys_name = platform.system()
    if sys_name == "Windows":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "ChakraSatAI"
    if sys_name == "Darwin":
        return Path.home() / "Library" / "Application Support" / "ChakraSatAI"
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg else (Path.home() / ".local" / "share")
    return base / "chakrasat-ai"


def get_models_dir() -> Path:
    return get_data_dir() / "models"


def get_db_path() -> Path:
    return get_data_dir() / "chakrasat_spatial.duckdb"


def get_venv_dir() -> Path:
    return get_data_dir() / "venv"


def get_model_search_dirs() -> list[Path]:
    return [
        get_models_dir(),
        Path.home() / ".vigyan" / "models",
        Path.home() / "ai-workspace" / "llm training" / "local_test",
    ]
