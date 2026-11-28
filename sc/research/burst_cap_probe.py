#!/usr/bin/env python3
"""R10 per-model burst cap probe (NVIDIA NIM free tier).

Fires controlled sequential bursts at 5, 10 and 20 RPM at three key NIM
models and records exactly when HTTP 429s start, to test the advertised
"up to 40 RPM for most models" assumption per model (see
~/projects/nvidia-nim-kit/HANDOFF.md §3/§6 R10).

Method:
  - one burst at a time, bursts separated by >= GAP_SECONDS (2+ min);
  - per model: 5 RPM x 10 req, 10 RPM x 15 req, 20 RPM x 25 req = 50 req
    (hard cap: <= 60 requests per model, enforced below);
  - requests inside a burst are paced to 60/RPM seconds start-to-start;
  - 429s are recorded, never retried (a retry would re-trip the ~60 s
    window and count against the budget);
  - raw per-request timings are appended to
    ~/.local/share/mdd/logs/burst_cap_results.json after every burst, so a
    crash never loses completed bursts.

Key resolution (HANDOFF §1: auth.json beats the env var for pi):
  ~/.pi/agent/auth.json["nvidia-nim"].key, then ["nvidia"].key, then
  $NVIDIA_NIM_API_KEY. Endpoint: https://integrate.api.nvidia.com/v1.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://integrate.api.nvidia.com/v1"
AUTH_PATH = Path.home() / ".pi" / "agent" / "auth.json"
API_KEY_ENV_VAR = "NVIDIA_NIM_API_KEY"

OUT_PATH = Path.home() / ".local" / "share" / "mdd" / "logs" / "burst_cap_results.json"

ASSUMED_RPM = 40  # advertised "up to 40 RPM for most models"
MAX_REQUESTS_PER_MODEL = 60

MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-bolt-e4b",
    "mistralai/mistral-large-4-1t-a52b",
]

# (target_rpm, n_requests); sum = 50 <= MAX_REQUESTS_PER_MODEL
BURSTS = [(5, 10), (10, 15), (20, 25)]

GAP_SECONDS = 125.0  # >= 2 minutes between bursts (and between models)
REQUEST_TIMEOUT_SECONDS = 60.0

PROBE_PAYLOAD = {
    "messages": [{"role": "user", "content": "Reply with exactly: OK"}],
    "max_tokens": 16,
    "temperature": 0.0,
}

HEADER_PREFIXES = ("retry-after", "x-ratelimit")


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def load_api_key() -> tuple[str, str]:
    """Return (key, source). auth.json entries win over the env var."""
    if AUTH_PATH.exists():
        data = json.loads(AUTH_PATH.read_text(encoding="utf-8"))
        for entry_name in ("nvidia-nim", "nvidia"):
            entry = data.get(entry_name)
            if isinstance(entry, dict) and entry.get("key"):
                return entry["key"], f"auth.json[{entry_name}]"
    key = os.environ.get(API_KEY_ENV_VAR)
    if key:
        return key, f"env[{API_KEY_ENV_VAR}]"
    raise SystemExit(f"No NIM API key: set {API_KEY_ENV_VAR} or auth.json nvidia entry")


def interesting_headers(resp: requests.Response) -> dict[str, str]:
    return {
        k: v
        for k, v in resp.headers.items()
        if k.lower().startswith(HEADER_PREFIXES)
    }


def fire_one(session: requests.Session, model: str, api_key: str, seq: int, rpm: int) -> dict:
    """One paced request; never retries. Returns the raw timing record."""
    start_epoch = time.time()
    rec = {
        "seq": seq,
        "burst_rpm": rpm,
        "start_utc": datetime.fromtimestamp(start_epoch, timezone.utc).isoformat(timespec="milliseconds"),
        "start_epoch": round(start_epoch, 3),
    }
    payload = dict(PROBE_PAYLOAD, model=model)
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        resp = session.post(
            f"{BASE_URL}/chat/completions",
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        rec.update(
            status=resp.status_code,
            end_utc=utcnow(),
            latency_ms=round((time.time() - start_epoch) * 1000, 1),
            rate_limit_headers=interesting_headers(resp),
            error=None if resp.status_code == 200 else resp.text[:300],
        )
    except requests.RequestException as exc:
        rec.update(
            status=None,
            end_utc=utcnow(),
            latency_ms=round((time.time() - start_epoch) * 1000, 1),
            rate_limit_headers={},
            error=f"{type(exc).__name__}: {exc}",
        )
    return rec


def run_burst(session: requests.Session, model: str, api_key: str, rpm: int, n: int) -> dict:
    """Fire n requests paced to rpm start-to-start. Returns burst summary."""
    interval = 60.0 / rpm
    burst_start = time.time()
    requests_log: list[dict] = []
    for i in range(n):
        target = burst_start + i * interval
        delay = target - time.time()
        if delay > 0:
            time.sleep(delay)
        rec = fire_one(session, model, api_key, seq=i + 1, rpm=rpm)
        requests_log.append(rec)
        line = (
            f"  [{model.split('/')[-1]}] {rpm} RPM req {i + 1}/{n} -> "
            f"HTTP {rec['status']} in {rec['latency_ms']} ms"
        )
        if rec["status"] == 429:
            line += "  <-- 429"
        print(line, flush=True)
    statuses: dict[str, int] = {}
    for rec in requests_log:
        statuses[str(rec["status"])] = statuses.get(str(rec["status"]), 0) + 1
    first_429 = next((r["seq"] for r in requests_log if r["status"] == 429), None)
    span_s = (requests_log[-1]["start_epoch"] + requests_log[-1]["latency_ms"] / 1000.0) - requests_log[0]["start_epoch"]
    ok = statuses.get("200", 0)
    return {
        "target_rpm": rpm,
        "planned_requests": n,
        "start_utc": requests_log[0]["start_utc"],
        "end_utc": requests_log[-1]["end_utc"],
        "span_seconds": round(span_s, 1),
        "status_counts": statuses,
        "ok_requests": ok,
        "effective_ok_rpm": round(ok / (span_s / 60.0), 2) if span_s > 0 else None,
        "first_429_seq": first_429,
        "first_429_utc": next((r["start_utc"] for r in requests_log if r["status"] == 429), None),
        "requests": requests_log,
    }


def observed_cap(bursts: list[dict]) -> dict:
    """Derive the observed cap from burst results, ascending RPM."""
    clean = [b["target_rpm"] for b in bursts if b["status_counts"].get("429", 0) == 0]
    throttled = [b["target_rpm"] for b in bursts if b["status_counts"].get("429", 0) > 0]
    if throttled and throttled[0] == 5:
        cap = "< 5 RPM (429s at the 5 RPM burst)"
    elif clean:
        cap = f">= {max(clean)} RPM sustained with zero 429s"
    else:
        cap = "unknown (429s at every tested rate)"
    if throttled:
        cap += f"; 429s first appear at {min(throttled)} RPM"
    return {
        "observed_cap": cap,
        "clean_burst_rpms": clean,
        "throttled_burst_rpms": throttled,
        "vs_assumed_40_rpm": (
            "below the 40 RPM assumption" if throttled and max(throttled) < ASSUMED_RPM
            else "consistent with the 40 RPM assumption (no 429 up to 20 RPM)"
        ),
    }


def save_results(path: Path, results: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--models", nargs="*", default=MODELS, help="subset of models to probe")
    parser.add_argument("--out", type=Path, default=OUT_PATH, help="results JSON path")
    parser.add_argument("--gap-seconds", type=float, default=GAP_SECONDS,
                        help="pause between bursts/models (>= 120 required)")
    parser.add_argument("--smoke", action="store_true",
                        help="send one request per model only (auth/endpoint check, not saved)")
    args = parser.parse_args()

    if args.gap_seconds < 120:
        parser.error("--gap-seconds must be >= 120 (2+ minutes between bursts)")
    total_per_model = sum(n for _, n in BURSTS)
    if total_per_model > MAX_REQUESTS_PER_MODEL:
        parser.error(f"burst plan exceeds {MAX_REQUESTS_PER_MODEL} requests per model")

    api_key, key_source = load_api_key()
    print(f"API key source: {key_source}", flush=True)
    print(f"Endpoint: {BASE_URL}/chat/completions", flush=True)
    print(f"Burst plan per model: {BURSTS} = {total_per_model} req (cap {MAX_REQUESTS_PER_MODEL}), "
          f"gap {args.gap_seconds}s", flush=True)

    session = requests.Session()

    if args.smoke:
        for model in args.models:
            rec = fire_one(session, model, api_key, seq=1, rpm=0)
            print(f"SMOKE {model}: HTTP {rec['status']} in {rec['latency_ms']} ms "
                  f"err={rec['error']}", flush=True)
        return 0

    results: dict = {
        "probe": "R10 per-model burst cap probe",
        "started_utc": utcnow(),
        "endpoint": f"{BASE_URL}/chat/completions",
        "api_key_source": key_source,
        "assumed_rpm": ASSUMED_RPM,
        "burst_plan": [{"rpm": r, "requests": n} for r, n in BURSTS],
        "gap_seconds_between_bursts": args.gap_seconds,
        "max_requests_per_model": MAX_REQUESTS_PER_MODEL,
        "models": {},
    }

    for mi, model in enumerate(args.models):
        if mi > 0:
            print(f"Waiting {args.gap_seconds}s before next model...", flush=True)
            time.sleep(args.gap_seconds)
        model_result: dict = {"bursts": [], "total_requests": 0}
        print(f"=== MODEL {model} ===", flush=True)
        for bi, (rpm, n) in enumerate(BURSTS):
            if bi > 0:
                print(f"Waiting {args.gap_seconds}s before next burst...", flush=True)
                time.sleep(args.gap_seconds)
            print(f"--- burst {bi + 1}/{len(BURSTS)}: {rpm} RPM x {n} ---", flush=True)
            burst = run_burst(session, model, api_key, rpm, n)
            model_result["bursts"].append(burst)
            model_result["total_requests"] += n
            results["models"][model] = model_result
            results["finished_utc"] = utcnow()
            save_results(args.out, results)  # persist after every burst
        model_result.update(observed_cap(model_result["bursts"]))
        all_reqs = [r for b in model_result["bursts"] for r in b["requests"]]
        first_429 = next((r for r in all_reqs if r["status"] == 429), None)
        model_result["first_429"] = (
            {"burst_rpm": first_429["burst_rpm"], "seq": first_429["seq"], "utc": first_429["start_utc"]}
            if first_429 else None
        )
        save_results(args.out, results)
        print(f"=== {model}: total {model_result['total_requests']} req, "
              f"cap {model_result['observed_cap']}", flush=True)

    results["finished_utc"] = utcnow()
    summary = {
        "assumed_rpm": ASSUMED_RPM,
        "per_model": {
            m: {
                "total_requests": r["total_requests"],
                "observed_cap": r["observed_cap"],
                "vs_assumed_40_rpm": r["vs_assumed_40_rpm"],
                "first_429": r["first_429"],
                "burst_status_counts": [
                    {"rpm": b["target_rpm"], "counts": b["status_counts"],
                     "first_429_seq": b["first_429_seq"], "effective_ok_rpm": b["effective_ok_rpm"]}
                    for b in r["bursts"]
                ],
            }
            for m, r in results["models"].items()
        },
    }
    results["summary"] = summary
    save_results(args.out, results)

    print("\n===== R10 SUMMARY (observed caps vs 40 RPM assumption) =====", flush=True)
    for m, s in summary["per_model"].items():
        print(f"{m}: {s['total_requests']} req | {s['observed_cap']} | {s['vs_assumed_40_rpm']}", flush=True)
        for b in s["burst_status_counts"]:
            print(f"    {b['rpm']:>2} RPM burst: {b['counts']} first_429_seq={b['first_429_seq']} "
                  f"effective_ok_rpm={b['effective_ok_rpm']}", flush=True)
    print(f"Raw timings saved to {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
