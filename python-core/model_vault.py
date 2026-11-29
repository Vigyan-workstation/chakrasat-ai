"""
Hugging Face Model Vault for ChakraSat AI.
Manages pre-configured local AI models (Gemma 4 E2B + Molmo2 4B) with 1-click download
and local cache verification.
"""
import argparse
import json
import os
from pathlib import Path
from huggingface_hub import HfApi, hf_hub_download, snapshot_download

MODELS_DIR = Path.home() / ".local" / "share" / "chakrasat-ai" / "models"

PRECONFIGURED_MODELS = {
    "gemma4-e2b": {
        "id": "gemma4-e2b",
        "name": "Gemma 4 E2B (4-bit)",
        "role": "Scientific & Tactical Brain",
        "repo_id": "unsloth/gemma-4-E2B-it-GGUF",
        "filename": "gemma-4-E2B-it-Q4_K_M.gguf",
        "size_est": "~1.5 GB",
        "ram_est": "~1.8 GB RAM",
        "type": "gguf",
    },
    "molmo2-4b": {
        "id": "molmo2-4b",
        "name": "Molmo2 4B (Vision & Pointing)",
        "role": "Satellite Visual Grounding Eyes",
        "repo_id": "allenai/Molmo2-4B",
        "filename": None,
        "size_est": "~2.6 GB",
        "ram_est": "~3.0 GB RAM",
        "type": "snapshot",
    },
}


def get_dir_size_mb(path: Path) -> float:
    if not path.exists():
        return 0.0
    if path.is_file():
        return round(path.stat().st_size / (1024 * 1024), 1)
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return round(total / (1024 * 1024), 1)


def get_status() -> dict:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for key, cfg in PRECONFIGURED_MODELS.items():
        target_path = MODELS_DIR / key
        if cfg["type"] == "gguf" and cfg["filename"]:
            file_path = target_path / cfg["filename"]
            matched = file_path if file_path.exists() else next(target_path.rglob("*.gguf"), None)
            downloaded = matched is not None and matched.exists()
            size_mb = get_dir_size_mb(matched) if downloaded else 0.0
            local_path = str(matched) if downloaded else None
        else:
            downloaded = target_path.exists() and any(target_path.iterdir())
            size_mb = get_dir_size_mb(target_path)
            local_path = str(target_path) if downloaded else None

        items.append({
            **cfg,
            "downloaded": downloaded,
            "size_mb": size_mb,
            "local_path": local_path,
        })
    return {"status": "ok", "models_dir": str(MODELS_DIR), "models": items}


def download_model(model_key: str) -> dict:
    if model_key not in PRECONFIGURED_MODELS:
        return {"status": "error", "error": f"Unknown model key: {model_key}"}

    cfg = PRECONFIGURED_MODELS[model_key]
    target_dir = MODELS_DIR / model_key
    target_dir.mkdir(parents=True, exist_ok=True)

    try:
        if cfg["type"] == "gguf" and cfg["filename"]:
            # Try exact filename first; if repo uses different casing, find matching Q4_K_M gguf
            api = HfApi()
            files = api.list_repo_files(repo_id=cfg["repo_id"])
            ggufs = [f for f in files if f.lower().endswith(".gguf")]
            chosen = next((f for f in ggufs if "q4_k_m" in f.lower()), ggufs[0] if ggufs else cfg["filename"])
            local_file = hf_hub_download(
                repo_id=cfg["repo_id"],
                filename=chosen,
                local_dir=str(target_dir),
            )
            return {
                "status": "ok",
                "model_id": model_key,
                "local_path": local_file,
                "message": f"Downloaded {chosen} from {cfg['repo_id']}",
            }
        else:
            local_path = snapshot_download(
                repo_id=cfg["repo_id"],
                local_dir=str(target_dir),
                ignore_patterns=["*.msgpack", "*.h5", "*.ot"],
            )
            return {
                "status": "ok",
                "model_id": model_key,
                "local_path": local_path,
                "message": f"Downloaded {cfg['repo_id']} to {local_path}",
            }
    except Exception as e:
        return {"status": "error", "model_id": model_key, "error": str(e)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--action", choices=["status", "download"], default="status")
    parser.add_argument("--model", type=str, default="")
    args = parser.parse_args()

    if args.action == "status":
        print(json.dumps(get_status(), indent=2))
    elif args.action == "download":
        print(json.dumps(download_model(args.model), indent=2))
