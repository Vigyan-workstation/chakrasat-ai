"""
Cross-Platform Local llama.cpp Server Manager for ChakraSat AI.
Supports Linux, macOS, and Windows (no Unix-only pkill or hard-required fcntl).
"""
import argparse
import json
import os
import platform
import secrets
import shutil
import signal
import subprocess
import time
from pathlib import Path
import requests
from paths import get_data_dir, get_model_search_dirs

try:
    import fcntl
except ImportError:
    fcntl = None

LLAMA_HOST = "127.0.0.1"
LLAMA_PORT = 8080
LLAMA_BASE_URL = f"http://{LLAMA_HOST}:{LLAMA_PORT}"
STATE_DIR = get_data_dir()
LOG_PATH = STATE_DIR / "llama-server.log"
PID_PATH = STATE_DIR / "llama-server.pid"
KEY_PATH = STATE_DIR / "llama-server.key"

SEARCH_DIRS = get_model_search_dirs()


def _get_or_create_api_key() -> str:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if KEY_PATH.is_file():
        existing = KEY_PATH.read_text(encoding="utf-8").strip()
        if existing:
            return existing
    token = secrets.token_urlsafe(32)
    KEY_PATH.write_text(token, encoding="utf-8")
    if platform.system() != "Windows":
        try:
            os.chmod(KEY_PATH, 0o600)
        except OSError:
            pass
    return token


def get_llama_headers() -> dict[str, str]:
    if KEY_PATH.is_file():
        token = KEY_PATH.read_text(encoding="utf-8").strip()
        if token:
            return {"Authorization": f"Bearer {token}"}
    return {}


def find_llama_candidates() -> list[tuple[str, str]]:
    is_win = platform.system() == "Windows"
    names = ["llama-server.exe", "llama-server"] if is_win else ["llama-server"]
    sys_name = platform.system()
    if sys_name == "Darwin":
        backend_order = ("metal", "cpu")
    else:
        backend_order = ("vulkan", "cpu")

    search_roots: list[Path] = []
    res_env = os.environ.get("CHAKRASAT_RESOURCE_DIR", "").strip()
    if res_env:
        rp = Path(res_env)
        search_roots.extend([rp / "llama-backends", rp / "resources" / "llama-backends"])
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        search_roots.append(Path(meipass) / "llama-backends")
    here = Path(__file__).resolve().parent
    search_roots.append(here.parent / "src-tauri" / "resources" / "llama-backends")

    candidates: list[tuple[str, str]] = []
    seen_paths: set[str] = set()

    for root in search_roots:
        for backend in backend_order:
            for nm in names:
                cand = root / backend / nm
                if cand.is_file():
                    s = str(cand)
                    if s not in seen_paths:
                        seen_paths.add(s)
                        candidates.append((backend, s))

    for nm in names:
        w = shutil.which(nm)
        if w and w not in seen_paths:
            seen_paths.add(w)
            candidates.append(("system", w))

    for extra in (
        str(Path.home() / ".local" / "bin" / ("llama-server.exe" if is_win else "llama-server")),
        "/opt/homebrew/bin/llama-server",
        "/usr/local/bin/llama-server",
    ):
        if Path(extra).is_file() and extra not in seen_paths:
            seen_paths.add(extra)
            candidates.append(("system", extra))

    return candidates


def find_llama_binary() -> str | None:
    cands = find_llama_candidates()
    return cands[0][1] if cands else None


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
    headers = get_llama_headers()
    try:
        r = requests.get(f"{LLAMA_BASE_URL}/health", headers=headers, timeout=timeout)
        if r.status_code == 200:
            models = []
            try:
                mr = requests.get(f"{LLAMA_BASE_URL}/v1/models", headers=headers, timeout=timeout)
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


def _launch_server_locked(
    model_path: str | None,
    wait_sec: int,
    ctx_size: int = 2048,
    threads: int | None = None,
    gpu_layers: int | None = None,
) -> dict:
    health = check_health(timeout=1.0)
    if health["running"]:
        return {"status": "ok", "already_running": True, **health}

    candidates = find_llama_candidates()
    if not candidates:
        return {"status": "error", "error": "Bundled llama-server binary not found."}

    ggufs = find_gguf_models()
    chosen = model_path or (ggufs[0]["path"] if ggufs else None)
    if not chosen or not Path(chosen).is_file() or Path(chosen).suffix.lower() != ".gguf":
        return {"status": "error", "error": "No valid .gguf model found on disk. Download one in Vault."}

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    api_key = _get_or_create_api_key()
    resolved_threads = threads if (threads and threads > 0) else min(8, max(2, (os.cpu_count() or 4) - 1))
    resolved_ctx = max(512, min(8192, ctx_size))

    last_err = "llama-server failed to start"
    for backend, bin_path in candidates:
        log_f = open(LOG_PATH, "ab")
        cmd = [
            bin_path,
            "-m", chosen,
            "--host", LLAMA_HOST,
            "--port", str(LLAMA_PORT),
            "--api-key", api_key,
            "-c", str(resolved_ctx),
            "-t", str(resolved_threads),
            "--load-mode", "none",
            "--jinja",
        ]
        if backend == "cpu":
            cmd.extend(["-ngl", "0"])
        elif gpu_layers is not None:
            cmd.extend(["-ngl", str(gpu_layers)])

        env = os.environ.copy()
        bin_dir = str(Path(bin_path).parent)
        if platform.system() == "Linux":
            env["LD_LIBRARY_PATH"] = f"{bin_dir}:{env.get('LD_LIBRARY_PATH', '')}".rstrip(":")
        elif platform.system() == "Darwin":
            env["DYLD_LIBRARY_PATH"] = f"{bin_dir}:{env.get('DYLD_LIBRARY_PATH', '')}".rstrip(":")
        else:
            env["PATH"] = f"{bin_dir};{env.get('PATH', '')}"

        kwargs = {"stdout": log_f, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL, "env": env}
        if platform.system() == "Windows":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True

        proc = subprocess.Popen(cmd, **kwargs)
        log_f.close()
        PID_PATH.write_text(str(proc.pid))

        deadline = time.time() + wait_sec
        failed_early = False
        while time.time() < deadline:
            if proc.poll() is not None:
                last_err = f"{backend} llama-server exited with code {proc.returncode}. Check {LOG_PATH}."
                failed_early = True
                break
            h = check_health(timeout=1.0)
            if h["running"]:
                return {"status": "ok", "backend": backend, "started_model": Path(chosen).name, **h}
            time.sleep(0.5)
        if not failed_early:
            last_err = f"{backend} llama-server timed out after {wait_sec}s. Check {LOG_PATH}."
            try:
                proc.terminate()
            except Exception:
                pass

    return {"status": "error", "error": last_err}


def start_llama_server(
    model_path: str | None = None,
    wait_sec: int = 45,
    ctx_size: int = 2048,
    threads: int | None = None,
    gpu_layers: int | None = None,
) -> dict:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if fcntl is not None:
        with open(STATE_DIR / "llama-server.lock", "w") as lock_f:
            fcntl.flock(lock_f, fcntl.LOCK_EX)
            return _launch_server_locked(model_path, wait_sec, ctx_size, threads, gpu_layers)
    return _launch_server_locked(model_path, wait_sec, ctx_size, threads, gpu_layers)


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
    parser.add_argument("--ctx-size", type=int, default=2048)
    parser.add_argument("--threads", type=int, default=0)
    parser.add_argument("--gpu-layers", type=int, default=None)
    args = parser.parse_args()

    if args.action == "status":
        print(json.dumps({"status": "ok", **check_health()}, indent=2))
    elif args.action == "stop":
        print(json.dumps(stop_llama_server(), indent=2))
    else:
        t = args.threads if args.threads > 0 else None
        print(json.dumps(start_llama_server(args.model, ctx_size=args.ctx_size, threads=t, gpu_layers=args.gpu_layers), indent=2))
