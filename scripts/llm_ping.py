#!/usr/bin/env python3
"""Check the configured LLM endpoint in a few seconds: is it reachable, does it know the model, does it honour JSON mode.

  python3 scripts/llm_ping.py              # one request
  python3 scripts/llm_ping.py --repeat 5   # latency over five requests (min / median / max)

It reads the same settings as the app (LLM_API_KEY, LLM_BASE_URL, LLM_MODEL; OPENAI_* still work) through app/llm_config.py.
It prints the HOST and the model, never the key, and removes the key from any error text it shows.

Exit codes: 0 all good | 1 the endpoint answered but something is wrong (model, JSON mode, HTTP error) | 2 no LLM configured.
It needs no tuning: it sends a few words and asks for {"ok": true}. Nothing from the app's data is sent.
"""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Callable, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import llm_config  # noqa: E402


def _default_client(timeout: float):
    import httpx

    return httpx.Client(timeout=timeout)


def ping(argv: Optional[List[str]] = None, client_factory: Callable[[float], Any] = _default_client, out: Callable[[str], None] = print) -> int:
    ap = argparse.ArgumentParser(description="Check the configured LLM endpoint.")
    ap.add_argument("--repeat", type=int, default=1, help="number of chat requests (default 1)")
    ap.add_argument("--timeout", type=float, default=15.0, help="seconds per request (default 15)")
    args = ap.parse_args(argv)

    def say(text: str) -> None:
        out(llm_config.redact(text))

    if not llm_config.llm_configured():
        say("No LLM configured: set LLM_API_KEY (and LLM_BASE_URL, LLM_MODEL), or the older OPENAI_* names.")
        say("The app runs fine without one (rules only).")
        return 2

    base, model = llm_config.llm_base_url(), llm_config.llm_model()
    headers = {"Authorization": f"Bearer {llm_config.llm_api_key()}"}
    say(f"endpoint : {llm_config.llm_host()}   (base path {base.split('://', 1)[-1].split('/', 1)[-1] or '/'})")
    say(f"model    : {model}")
    problems = 0
    client = client_factory(args.timeout)
    try:
        # 1. the model list (some compatible servers do not offer it: that is not an error)
        try:
            resp = client.get(f"{base}/models", headers=headers)
            if resp.status_code == 200:
                ids = [str(m.get("id", "")) for m in (resp.json().get("data") or []) if isinstance(m, dict)]
                listed = any(i == model or i.endswith("/" + model) for i in ids)
                say(f"models   : reachable, {len(ids)} listed, '{model}' {'is listed' if listed else 'is NOT in the list (some servers hide aliases)'}")
            else:
                say(f"models   : not available (HTTP {resp.status_code}); this is only informational")
        except Exception as exc:  # noqa: BLE001
            say(f"models   : not available ({type(exc).__name__}); this is only informational")

        # 2. a tiny chat request in JSON mode, timed
        body = {
            "model": model,
            "response_format": {"type": "json_object"},
            "temperature": 0,
            "max_tokens": 40,
            "messages": [
                {"role": "system", "content": "Reply with JSON only."},
                {"role": "user", "content": 'Return exactly {"ok": true}'},
            ],
        }
        latencies: List[float] = []
        json_ok = 0
        for i in range(max(1, args.repeat)):
            start = time.perf_counter()
            try:
                resp = client.post(f"{base}/chat/completions", headers=headers, json=body)
                elapsed = (time.perf_counter() - start) * 1000
                if resp.status_code != 200:
                    say(f"chat #{i + 1}  : HTTP {resp.status_code} after {elapsed:.0f} ms  {str(resp.text)[:160]}")
                    problems += 1
                    continue
                latencies.append(elapsed)
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                if isinstance(parsed, dict):
                    json_ok += 1
                else:
                    problems += 1
            except Exception as exc:  # noqa: BLE001
                elapsed = (time.perf_counter() - start) * 1000
                say(f"chat #{i + 1}  : FAILED after {elapsed:.0f} ms ({type(exc).__name__}: {str(exc)[:120]})")
                problems += 1
        if latencies:
            say(f"chat     : OK  {len(latencies)}/{max(1, args.repeat)} answered, latency min {min(latencies):.0f} ms, "
                f"median {statistics.median(latencies):.0f} ms, max {max(latencies):.0f} ms")
        say(f"json mode: {'OK' if json_ok == len(latencies) and latencies else 'FAILED (the answer was not a JSON object)'}")
        if not latencies or json_ok != len(latencies):
            problems += 1
    finally:
        close = getattr(client, "close", None)
        if close:
            close()

    say("RESULT   : " + ("all good" if problems == 0 else "problems found (see above)"))
    return 0 if problems == 0 else 1


if __name__ == "__main__":
    sys.exit(ping())
