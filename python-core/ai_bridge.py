"""
Local Dual-AI Bridge for ChakraSat AI.
Connects to local llama-server (Molmo2 4B for visual pointing + Gemma 4 E2B for reasoning).
"""
import argparse
import json
import requests


LLAMA_SERVER_URL = "http://127.0.0.1:8080/v1/chat/completions"


def query_ai(prompt: str, context: str = "", mode: str = "gemma4-e2b") -> dict:
    """Sends a prompt to local llama-server, with structured fallback if server is offline."""
    system_prompt = (
        "You are ChakraSat AI (powered by Gemma 4 E2B & Molmo2 4B), a sovereign planetary intelligence "
        "and aerospace mission copilot. Provide concise, rigorous technical briefings."
    )
    if mode == "molmo2-4b":
        system_prompt += " Output grounded pixel coordinates [y, x] and target anomaly classifications."

    payload = {
        "model": mode,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Context:\n{context}\n\nMission Query: {prompt}"},
        ],
        "max_tokens": 512,
        "temperature": 0.2,
    }

    try:
        resp = requests.post(LLAMA_SERVER_URL, json=payload, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        reply = data["choices"][0]["message"]["content"]
        return {"status": "live", "model": mode, "response": reply}
    except Exception as e:
        # Local llama-server is not running; return helpful diagnostic + structured mission synthesis
        return {
            "status": "offline_fallback",
            "model": mode,
            "server_url": LLAMA_SERVER_URL,
            "error": str(e),
            "response": (
                f"[Local AI Server Offline at {LLAMA_SERVER_URL}]\n"
                f"To enable live local inference, start llama-server with your 4-bit GGUF weights:\n"
                f"  llama-server -m gemma-4-e2b-q4_k_m.gguf --port 8080\n\n"
                f"Diagnostic Summary for Query: '{prompt[:80]}...'\n"
                f"• Context Length: {len(context)} chars\n"
                f"• Target Mode: {mode} (Ready for AVX2 CPU execution)"
            ),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", type=str, required=True)
    parser.add_argument("--context", type=str, default="")
    parser.add_argument("--mode", type=str, default="gemma4-e2b")
    args = parser.parse_args()

    print(json.dumps(query_ai(args.prompt, args.context, args.mode), indent=2))
