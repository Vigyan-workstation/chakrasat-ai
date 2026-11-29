"""
Local llama.cpp Server Manager for ChakraSat AI.
Discovers installed GGUF models (e.g. Gemma 4 E2B, Jigyasaya 2B, Gemma 4 E4B)
and manages the local llama-server OpenAI-compatible endpoint on 127.0.0.1:8080.
"""
import argparse
import fcntl
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
import requests

LLAMA_HOST = "127.0.0.1"
LLAMA_PORT = 8080
LLAMA_BASE_URL = f"http://{LLAMA_HOST}:{LLAMA_PORT}"
LOG_PATH = Path.home() / ".local" / "share" / "chakrasat-ai" / "llama-server.log"

SEARCH_DIRS = [
    Path.home() / ".vigyan" / "models",
    Path.home() / ".local" / "share" / "chakrasat-ai" / "models",
    Path.home() / "ai-workspace" / "llm training" / "local_test",
]


def find_llama_binary() -> str | None:
    for candidate in [
        shutil.which("llama-server"),
        str(Path.home() / ".local" / "bin" / "llama-server"),
    ]:
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def find_gguf_models() -> list[dict]:
    found = []
    seen = set()
    for d in SEARCH_DIRS:
        if not d.exists():
            continue
        for p in sorted(d.rglob("*.gguf")):
            rp = str(p.resolve())
            if rp in seen:
                continue
            seen.add(rp)
            size_gb = round(p.stat().st_size / (1024 ** 3), 2)
            found.append({
                "name": p.stem,
                "filename": p.name,
                "path": rp,
                "size_gb": size_gb,
            })
    # Prefer smaller/faster E2B or 2B models first for 7GB RAM systems
    found.sort(key=lambda m: (0 if "e2b" in m["name"].lower() else 1, m["size_gb"]))
    return found


def check_health(timeout: float = 1.5) -> dict:
    try:
        r = requests.get(f"{LLAMA_BASE_URL}/health", timeout=timeout)
        if r.status_code == 200:
            models = []
            try:
                mr = requests.get(f"{LLAMA_BASE_URL}/v1/models", timeout=timeout)
                if mr.status_code == 200:
                    models = [m.get("id") for m in mr.json().get("data", [])]
            except Exception:
                pass
            return {
                "running": True,
                "url": LLAMA_BASE_URL,
                "loaded_models": models,
                "available_ggufs": find_gguf_models(),
            }
    except Exception:
        pass
    return {
        "running": False,
        "url": LLAMA_BASE_URL,
        "loaded_models": [],
        "available_ggufs": find_gguf_models(),
    }


def start_llama_server(model_path: str | None = None, wait_sec: int = 30) -> dict:
    LOCK_PATH = LOG_PATH.parent / "llama-server.lock"
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK_PATH, "w") as lock_f:
        fcntl.flock(lock_f, fcntl.LOCK_EX)
        health = check_health(timeout=1.0)
        if health["running"]:
            return {"status": "ok", "already_running": True, **health}

        bin_path = find_llama_binary()
        if not bin_path:
            return {"status": "error", "error": "llama-server binary not found in ~/.local/bin or PATH"}

        ggufs = find_gguf_models()
        chosen = model_path or (ggufs[0]["path"] if ggufs else None)
        if not chosen or not Path(chosen).is_file():
            return {"status": "error", "error": "No .gguf model found on disk. Download one in Vault."}

        log_f = open(LOG_PATH, "ab")
        cmd = [
            bin_path,
            "-m", chosen,
            "--host", LLAMA_HOST,
            "--port", str(LLAMA_PORT),
            "-c", "1536",
            "-t", str(max(2, (os.cpu_count() or 4) // 2)),
            "--load-mode", "none",
            "--jinja",
        ]
        proc = subprocess.Popen(
            cmd,
            stdout=log_f,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        log_f.close()

        deadline = time.time() + wait_sec
        while time.time() < deadline:
            if proc.poll() is not None:
                return {
                    "status": "error",
                    "error": f"llama-server exited immediately with code {proc.returncode}. Check {LOG_PATH}.",
                }
            h = check_health(timeout=1.0)
            if h["running"]:
                return {"status": "ok", "started_model": Path(chosen).name, **h}
            time.sleep(0.5)

        return {
            "status": "error",
            "error": f"llama-server started with {Path(chosen).name} but did not become ready within {wait_sec}s. Check {LOG_PATH}.",
        }


def stop_llama_server() -> dict:
    try:
        subprocess.run(["pkill", "-f", "llama-server.*--port 8080"], check=False)
        time.sleep(0.5)
    except Exception as e:
        return {"status": "error", "error": str(e)}
    return {"status": "ok", "running": False, "message": "llama-server stopped and RAM freed"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--action", choices=["status", "start", "stop"], default="status")
    parser.add_argument("--model", type=str, default=None)
    args = parser.parse_args()

    if args.action == "status":
        print(json.dumps({"status": "ok", **check_health()}, indent=2))
    elif args.action == "stop":
        print(json.dumps(stop_llama_server(), indent=2))
    else:
        print(json.dumps(start_llama_server(args.model), indent=2))
