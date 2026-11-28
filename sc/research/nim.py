"""NIM API client with a persistent JSONL cache and bounded parallelism.

Reuses the endpoint conventions of sc/runner.py (NVIDIA NIM
OpenAI-compatible chat completions) but adds:
  - one append-only JSONL cache per call kind (chat / judge), keyed by a
    sha256 of the canonical request, so every stage is resumable and no
    probe is ever run twice;
  - content + reasoning_content + finish_reason extraction (the subject
    model is a reasoning model whose answer may be split across fields);
  - 429 backoff (60 s, up to 3 retries) matching sc/runner.py;
  - a bounded ThreadPoolExecutor helper for batches.

The API key resolution follows sc/generate_fixtures.py: $NVIDIA_NIM_API_KEY
first, then ~/.pi/agent/auth.json ("nvidia-nim" -> "key").
"""

from __future__ import annotations

import json
import hashlib
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable, Iterable

import requests

BASE_URL = "https://integrate.api.nvidia.com/v1"
API_KEY_ENV_VAR = "NVIDIA_NIM_API_KEY"
AUTH_PATH = Path.home() / ".pi" / "agent" / "auth.json"

SUBJECT_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"  # same as fixtures / v0
JUDGE_MODEL = "nvidia/nemotron-3.5-bolt-e4b"  # calibrated judge (kappa 0.451 vs 0.0)

RESEARCH_DIR = Path(__file__).resolve().parent
CACHE_DIR = RESEARCH_DIR / "cache"

RATE_LIMIT_BACKOFF_SECONDS = 60.0
MAX_RATE_LIMIT_RETRIES = 3
REQUEST_TIMEOUT_SECONDS = 180.0


class NimError(RuntimeError):
    """Base error for the NIM client."""


class RateLimitExceededError(NimError):
    """429 persisted past all backoff retries."""


def load_api_key() -> str:
    key = os.environ.get(API_KEY_ENV_VAR)
    if key:
        return key
    if AUTH_PATH.exists():
        data = json.loads(AUTH_PATH.read_text(encoding="utf-8"))
        entry = data.get("nvidia-nim") or {}
        key = entry.get("key") if isinstance(entry, dict) else None
        if key:
            return key
    raise NimError(
        f"No NVIDIA NIM API key: set {API_KEY_ENV_VAR} or add nvidia-nim.key to {AUTH_PATH}"
    )


def _request_key(model: str, messages: list[dict], temperature: float, max_tokens: int,
                 salt: str | None = None) -> str:
    canonical = json.dumps(
        {"model": model, "messages": messages, "temperature": temperature,
         "max_tokens": max_tokens, "salt": salt},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]


class JsonlCache:
    """Thread-safe append-only JSONL cache keyed by request hash."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._index: dict[str, dict] | None = None

    def _load(self) -> dict[str, dict]:
        if self._index is None:
            index: dict[str, dict] = {}
            if self.path.exists():
                with self.path.open(encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            rec = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        index[rec["key"]] = rec
            self._index = index
        return self._index

    def get(self, key: str) -> dict | None:
        with self._lock:
            return self._load().get(key)

    def put(self, key: str, record: dict) -> None:
        with self._lock:
            self._load()[key] = record
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def __len__(self) -> int:
        with self._lock:
            return len(self._load())


def chat(
    messages: list[dict],
    *,
    model: str,
    temperature: float = 0.0,
    max_tokens: int = 2048,
    cache: JsonlCache | None = None,
    api_key: str | None = None,
    salt: str | None = None,
) -> dict:
    """One chat completion; returns a normalized record.

    ``salt`` is included in the cache key but not the request payload: it
    distinguishes pre-registered repeat calls (reps) of an identical prompt
    without changing the prompt itself. Cached results return verbatim.
    """
    key = _request_key(model, messages, temperature, max_tokens, salt)
    if cache is not None:
        hit = cache.get(key)
        if hit is not None and hit.get("ok"):
            return hit

    token = api_key or load_api_key()
    url = f"{BASE_URL.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    record: dict[str, Any] = {"key": key, "model": model}
    retries = 0
    start = time.perf_counter()
    while True:
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
        except requests.RequestException as exc:
            record.update(ok=False, error=f"request failed: {exc}", latency_ms=round((time.perf_counter() - start) * 1000, 1))
            return record
        if resp.status_code == 200:
            body = resp.json()
            choice = body["choices"][0]
            msg = choice.get("message") or {}
            usage = body.get("usage") or {}
            record.update(
                ok=True,
                content=(msg.get("content") or ""),
                reasoning_content=(msg.get("reasoning_content") or ""),
                finish_reason=choice.get("finish_reason"),
                prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
                completion_tokens=int(usage.get("completion_tokens", 0) or 0),
                reasoning_tokens=int(usage.get("completion_tokens_details", {}).get("reasoning_tokens", 0) or 0)
                if usage.get("completion_tokens_details")
                else 0,
                latency_ms=round((time.perf_counter() - start) * 1000, 1),
                error=None,
            )
            if cache is not None:
                cache.put(key, record)
            return record
        if resp.status_code == 429:
            if retries >= MAX_RATE_LIMIT_RETRIES:
                raise RateLimitExceededError(
                    f"429 persisted after {retries} retries: {resp.text[:300]}"
                )
            retries += 1
            time.sleep(RATE_LIMIT_BACKOFF_SECONDS)
            continue
        record.update(
            ok=False,
            error=f"HTTP {resp.status_code}: {resp.text[:300]}",
            latency_ms=round((time.perf_counter() - start) * 1000, 1),
        )
        if cache is not None:
            cache.put(key, record)
        return record


def run_parallel(
    tasks: Iterable[tuple[str, Callable[[], Any]]],
    workers: int = 6,
    label: str = "batch",
    log_every: int = 25,
) -> list[Any]:
    """Run callables with bounded parallelism; log progress to stderr.

    tasks: iterable of (name, fn). Returns results in task order. Failures
    (exceptions) are returned as {"__error__": str} entries so one bad call
    cannot lose the batch.
    """
    tasks = list(tasks)
    results: dict[str, Any] = {}
    failures = 0
    done_count = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fn): name for name, fn in tasks}
        for fut in as_completed(futures):
            name = futures[fut]
            done_count += 1
            try:
                results[name] = fut.result()
            except Exception as exc:  # noqa: BLE001
                failures += 1
                results[name] = {"__error__": f"{type(exc).__name__}: {exc}"}
            if done_count % log_every == 0 or done_count == len(tasks):
                print(
                    f"[{label}] {done_count}/{len(tasks)} done"
                    + (f" ({failures} failed)" if failures else ""),
                    file=os.sys.stderr,
                    flush=True,
                )
    return [results.get(name) for name, _ in tasks]
