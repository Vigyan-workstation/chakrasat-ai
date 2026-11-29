"""
Cross-Platform Local llama.cpp Server Manager for ChakraSat AI.
Supports Linux, macOS, and Windows (no Unix-only pkill or hard-required fcntl).
"""
import argparse
import json
import os
import platform
import shutil
import signal
import subprocess
import time
from pathlib import Path
import requests

try:
    import fcntl
except ImportError:
    fcntl = None

LLAMA_HOST = "127.0.0.1"
LLAMA_PORT = 8080
LLAMA_BASE_URL = f"http://{LLAMA_HOST}:{LLAMA_PORT}"
STATE_DIR = Path.home() / ".local" / "share" / "chakrasat-ai"
LOG_PATH = STATE_DIR / "llama-server.log"
PID_PATH = STATE_DIR / "llama-server.pid"

SEARCH_DIRS = [
    Path.home() / ".vigyan" / "models",
    STATE_DIR / "models",
    Path.home() / "ai-workspace" / "llm training" / "local_test",
]


def find_llama_binary() -> str | None:
    is_win = platform.system() == "Windows"
    names = ["llama-server.exe", "llama-server"] if is_win else ["llama-server"]
    candidates = []
    for nm in names:
        w = shutil.which(nm)
        if w:
            candidates.append(w)
    candidates.extend([
        str(Path.home() / ".local" / "bin" / ("llama-server.exe" if is_win else "llama-server")),
        "/opt/homebrew/bin/llama-server",
        "/usr/local/bin/llama-server",
    ])
    for c in candidates:
        if c and Path(c).is_file():
            return c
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
            found.append({"name": p.stem, "filename": p.name, "path": rp, "size_gb": size_gb})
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


def _launch_server_locked(model_path: str | None, wait_sec: int) -> dict:
    health = check_health(timeout=1.0)
    if health["running"]:
        return {"status": "ok", "already_running": True, **health}

    bin_path = find_llama_binary()
    if not bin_path:
        return {"status": "error", "error": "llama-server binary not found in PATH or ~/.local/bin"}

    ggufs = find_gguf_models()
    chosen = model_path or (ggufs[0]["path"] if ggufs else None)
    if not chosen or not Path(chosen).is_file():
        return {"status": "error", "error": "No .gguf model found on disk. Download one in Vault."}

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    log_f = open(LOG_PATH, "ab")
    cmd = [
        bin_path,
        "-m", chosen,
        "--host", LLAMA_HOST,
        "--port", str(LLAMA_PORT),
        "-c", "2048",
        "-t", str(min(8, max(4, (os.cpu_count() or 4) - 1))),
        "--load-mode", "none",
        "--jinja",
    ]
    kwargs = {"stdout": log_f, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL}
    if platform.system() == "Windows":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True

    proc = subprocess.Popen(cmd, **kwargs)
    log_f.close()
    PID_PATH.write_text(str(proc.pid))

    deadline = time.time() + wait_sec
    while time.time() < deadline:
        if proc.poll() is not None:
            return {"status": "error", "error": f"llama-server exited with code {proc.returncode}. Check {LOG_PATH}."}
        h = check_health(timeout=1.0)
        if h["running"]:
            return {"status": "ok", "started_model": Path(chosen).name, **h}
        time.sleep(0.5)

    return {"status": "error", "error": f"llama-server timed out after {wait_sec}s. Check {LOG_PATH}."}


def start_llama_server(model_path: str | None = None, wait_sec: int = 45) -> dict:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if fcntl is not None:
        with open(STATE_DIR / "llama-server.lock", "w") as lock_f:
            fcntl.flock(lock_f, fcntl.LOCK_EX)
            return _launch_server_locked(model_path, wait_sec)
    return _launch_server_locked(model_path, wait_sec)


def stop_llama_server() -> dict:
    try:
        if PID_PATH.exists():
            pid = int(PID_PATH.read_text().strip())
            if platform.system() == "Windows":
                subprocess.run(["taskkill", "/PID", str(pid), "/F"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                os.kill(pid, signal.SIGTERM)
            PID_PATH.unlink(missing_ok=True)
        elif platform.system() != "Windows":
            subprocess.run(["pkill", "-f", "llama-server.*--port 8080"], check=False)
        time.sleep(0.4)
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
