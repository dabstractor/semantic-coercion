#!/usr/bin/env python3
"""
metrics.py — compute every STATE.md metrics table entry from real data sources.

Sources:
- ~/.local/share/sc-revive/runs.jsonl (revival ledger)
- git log (autonomous commits)
- ~/.local/share/sc-revive/heartbeat (running aggregates)
- ~/.pi/agent/crashes.json (abnormal terminations)
- ~/.pi/agent/auth.json (provider credentials with expiry)

Outputs JSON by default; --format=table for human-readable markdown table row.
"""

import json
import sys
import os
import subprocess
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from urllib.parse import urlparse

STATE_DIR = Path.home() / ".local/share/sc-revive"
RUNS_FILE = STATE_DIR / "runs.jsonl"
HEARTBEAT_FILE = STATE_DIR / "heartbeat"
REPO_ROOT = Path(__file__).parent.parent
CRASHES_FILE = Path.home() / ".pi/agent/crashes.json"
METRICS_HISTORY_FILE = STATE_DIR / "metrics_history.jsonl"
AUTH_FILE = Path.home() / ".pi/agent/auth.json"


def read_runs() -> List[Dict[str, Any]]:
    """Read all runs from runs.jsonl."""
    runs = []
    if RUNS_FILE.exists():
        with open(RUNS_FILE) as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        runs.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    return runs


def read_heartbeat() -> Dict[str, Any]:
    """Read heartbeat aggregates."""
    if HEARTBEAT_FILE.exists():
        try:
            with open(HEARTBEAT_FILE) as f:
                return json.load(f)
        except json.JSONDecodeError:
            pass
    return {}


def read_crashes() -> List[Dict[str, Any]]:
    """Read crashes.json."""
    if CRASHES_FILE.exists():
        try:
            with open(CRASHES_FILE) as f:
                return json.load(f)
        except json.JSONDecodeError:
            pass
    return []


def parse_ts(ts_str: str) -> Optional[datetime]:
    """Parse ISO timestamp string to datetime."""
    try:
        ts_str = ts_str.replace('Z', '+00:00')
        return datetime.fromisoformat(ts_str)
    except (ValueError, AttributeError):
        return None


def is_url(path_or_url: str) -> bool:
    """Check if a string is a URL (http/https)."""
    try:
        parsed = urlparse(path_or_url)
        return parsed.scheme in ('http', 'https') and bool(parsed.netloc)
    except Exception:
        return False


def compute_revival_coverage_24h(runs: List[Dict]) -> Tuple[Any, str]:
    """Compute hours with ≥1 ok run / hours with ≥1 run attempt in last 24h."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=24)

    recent_runs = [r for r in runs if parse_ts(r.get('ts', '')) and parse_ts(r.get('ts', '')) >= cutoff]
    if not recent_runs:
        return 0.0, "no runs in last 24h"

    # Hours with at least one run attempt
    hours_with_attempts = {
        parse_ts(r['ts']).replace(minute=0, second=0, microsecond=0, tzinfo=timezone.utc)
        for r in recent_runs if parse_ts(r.get('ts'))
    }
    # Hours with at least one ok run
    hours_with_ok = {
        parse_ts(r['ts']).replace(minute=0, second=0, microsecond=0, tzinfo=timezone.utc)
        for r in recent_runs if parse_ts(r.get('ts')) and r.get('result') == 'ok'
    }
    coverage = len(hours_with_ok) / len(hours_with_attempts) if hours_with_attempts else 0.0
    return round(coverage, 2), f"{len(hours_with_ok)}h ok / {len(hours_with_attempts)}h with attempts"


def compute_revival_fail_streak(runs: List[Dict], heartbeat: Dict) -> Tuple[int, str]:
    """Consecutive failed runs from heartbeat (authoritative)."""
    streak = heartbeat.get('consecutive_fail', 0)
    return streak, f"heartbeat: {streak}"

def compute_gap_max_24h(runs: List[Dict]) -> Tuple[float, str]:
    """L3: max minutes between consecutive result==ok entries in last 24h."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=24)

    ok_runs = [r for r in runs
               if parse_ts(r.get('ts', '')) and parse_ts(r.get('ts', '')) >= cutoff
               and r.get('result') == 'ok']

    if len(ok_runs) < 2:
        return 0.0, "fewer than 2 ok runs in last 24h"

    # Sort by timestamp and compute gaps
    ok_runs_sorted = sorted(ok_runs, key=lambda r: parse_ts(r['ts']))
    gaps = []
    for i in range(len(ok_runs_sorted) - 1):
        t1 = parse_ts(ok_runs_sorted[i]['ts'])
        t2 = parse_ts(ok_runs_sorted[i + 1]['ts'])
        if t1 and t2:
            gap_min = (t2 - t1).total_seconds() / 60.0
            gaps.append(gap_min)

    if not gaps:
        return 0.0, "no gap between ok runs"

    max_gap = max(gaps)
    return round(max_gap, 2), f"max gap: {max_gap:.1f} min between {len(gaps)} intervals"


def compute_budget_utilization(runs: List[Dict]) -> Tuple[Dict, str]:
    """L4: elapsed_s/3000 per timer run (smoke==0), report latest and mean."""
    # Filter runs where smoke != 1 (smoke test runs excluded)
    non_smoke_runs = [r for r in runs if r.get('smoke') != 1]

    # Get runs with elapsed_s (timer runs)
    elapsed_runs = [r for r in non_smoke_runs if 'elapsed_s' in r and r['elapsed_s'] > 0]

    if not elapsed_runs:
        return {'latest': 0.0, 'mean': 0.0}, "no elapsed timer runs found"

    # Compute utilization = elapsed_s / 3000 per run
    utilizations = [r['elapsed_s'] / 3000.0 for r in elapsed_runs]

    # Sort by timestamp for latest
    sorted_runs = sorted(elapsed_runs, key=lambda r: parse_ts(r.get('ts', '')) or datetime.min, reverse=True)
    latest_util = utilizations[0] if utilizations else 0.0
    mean_util = sum(utilizations) / len(utilizations) if utilizations else 0.0

    result = {'latest': round(latest_util, 3), 'mean': round(mean_util, 3)}
    return result, f"latest: {latest_util:.3f}, mean: {mean_util:.3f} across {len(utilizations)} runs"



def compute_hours_since_progress(runs: List[Dict]) -> Tuple[str, str]:
    """Hours since last autonomous commit from git log (whole repo, revive( pattern)."""
    try:
        result = subprocess.run(
            ['git', 'log', '--since=30 days ago', '--format=%H %ct %s'],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=10
        )
        commits = result.stdout.strip().split('\n') if result.stdout.strip() else []

        autonomous_commits = []
        for line in commits:
            parts = line.split(' ', 2)
            if len(parts) >= 3:
                commit_hash, ts_str, msg = parts
                # Match revive( pattern anywhere in message
                if 'revive(' in msg and msg.strip().startswith('revive('):
                    try:
                        commit_time = datetime.fromtimestamp(int(ts_str), tz=timezone.utc)
                        autonomous_commits.append((commit_time, msg))
                    except (ValueError, OSError):
                        pass

        if not autonomous_commits:
            return "unmeasured", "no autonomous revive( commits in git log (30d)"

        last_commit_time, last_msg = max(autonomous_commits, key=lambda x: x[0])
        hours_ago = (datetime.now(timezone.utc) - last_commit_time).total_seconds() / 3600
        return f"~{int(hours_ago)}", f"last: {last_msg} at {last_commit_time.isoformat()}"

    except (subprocess.SubprocessError, FileNotFoundError):
        return "unmeasured", "git not available"


def compute_runs_with_progress_ratio_7d(runs: List[Dict]) -> Tuple[str, str]:
    """Runs with progress / total runs in last 7 days. Compare JSON booleans safely."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=7)

    recent_runs = [r for r in runs if parse_ts(r.get('ts', '')) and parse_ts(r.get('ts', '')) >= cutoff]
    if not recent_runs:
        return "unmeasured", "no runs in last 7 days"

    total = len(recent_runs)
    # Safe boolean comparison: progress == True (not truthy)
    with_progress = sum(1 for r in recent_runs if r.get('progress') is True)
    ratio = with_progress / total if total > 0 else 0
    return f"{ratio:.2f}", f"{with_progress}/{total} runs had progress"


def compute_goal_metrics_defined() -> Tuple[str, str]:
    """Count metrics in STATE.md table that have both source and target defined."""
    state_file = REPO_ROOT / "autonomy/STATE.md"
    if not state_file.exists():
        return "unmeasured", "STATE.md not found"

    with open(state_file) as f:
        content = f.read()

    lines = content.split('\n')
    in_table = False
    metrics_with_source_target = 0
    total_metrics = 0

    for line in lines:
        if line.strip().startswith('| metric |'):
            in_table = True
            continue
        if in_table and line.strip().startswith('|---'):
            continue
        if in_table and line.strip().startswith('|'):
            total_metrics += 1
            parts = [p.strip() for p in line.split('|')]
            if len(parts) >= 4:  # metric | definition/source | value | (maybe more)
                definition = parts[2]  # definition / source column
                value = parts[3] if len(parts) > 3 else ''
                # Has source if definition contains '—' (em dash separator) and value is not "unmeasured"
                if definition and '—' in definition and value and value != 'unmeasured':
                    metrics_with_source_target += 1
        elif in_table and not line.strip().startswith('|'):
            in_table = False

    # The table header says "definition / source" — count rows where both are present
    return f"{metrics_with_source_target}/{total_metrics} table rows with source+target", f"parsed from STATE.md table ({total_metrics} rows)"


def compute_mdd_supervisor_cycle_success_24h() -> Tuple[str, str]:
    """MDD supervisor legacy system - compute from its logs if available, else report state."""
    # Check for MDD supervisor logs in the actual location
    mdd_log_dir = Path.home() / ".local/share/mdd"
    supervisor_log = mdd_log_dir / "logs" / "supervisor.log"
    if not supervisor_log.exists():
        return "unmeasured", "MDD supervisor log not found"

    # Parse supervisor.log for cycles in last 24h
    now = time.time()
    cutoff = now - 86400
    total_cycles = 0
    ok_cycles = 0

    try:
        with open(supervisor_log) as f:
            for line in f:
                # Parse timestamp from line: "2026-11-28T10:59:58Z [supervisor] starting cycle #946..."
                if '[supervisor]' in line and ('starting cycle' in line or ('cycle #' in line and 'finished' in line)):
                    # Extract timestamp
                    ts_str = line.split('Z')[0] + 'Z'
                    try:
                        log_time = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
                        if log_time.timestamp() < cutoff:
                            continue
                    except (ValueError, AttributeError):
                        continue

                    if 'finished' in line and 'rc=' in line:
                        total_cycles += 1
                        if 'rc=0' in line:
                            ok_cycles += 1
    except Exception:
        pass

    if total_cycles == 0:
        return "unmeasured", "no MDD cycles in last 24h"

    success_rate = ok_cycles / total_cycles
    return f"{success_rate:.2f}", f"{ok_cycles}/{total_cycles} cycles ok in 24h (fail streak: {total_cycles - ok_cycles})"


def compute_consecutive_healthy_runs() -> Tuple[str, str]:
    """Consecutive unattended HEALTHY runs - tracks G44 gate progress (target: 7)."""
    runs = read_runs()
    if not runs:
        return "unmeasured", "runs.jsonl — no runs"

    # Sort by timestamp descending
    runs_sorted = sorted(runs, key=lambda r: parse_ts(r.get('ts', '')) or datetime.min, reverse=True)

    consecutive = 0
    for run in runs_sorted:
        if run.get('result') == 'ok' and run.get('smoke') != 1:
            consecutive += 1
        else:
            break

    return str(consecutive), f"runs.jsonl — target: >=7 consecutive HEALTHY (G44 gate), current: {consecutive}"


def compute_revive_commits_7d() -> List[Dict[str, Any]]:
    """Get all revive( commits from the last 7 days with their file stats."""
    try:
        result = subprocess.run(
            ['git', 'log', '--numstat', '--since=7 days ago', '--grep=^revive(',
             '--format=@@%H %ct'],   # explicit record separator: --numstat emits no blank lines between commits
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=60
        )
        commits_raw = [b for b in ('\n' + result.stdout.strip()).split('\n@@') if b.strip()] if result.stdout.strip() else []

        commits = []
        for block in commits_raw:
            lines = block.strip().split('\n')
            if not lines:
                continue
            header = lines[0].strip()
            parts = header.split(' ')
            if len(parts) >= 2:
                try:
                    commit_hash = parts[0]
                    commit_time = datetime.fromtimestamp(int(parts[1]), tz=timezone.utc)
                    file_changes = []
                    lines_changed = 0
                    for line in lines[1:]:
                        if '\t' in line:
                            add_str, del_str = line.split('\t', 1)
                            try:
                                adds = int(add_str) if add_str else 0
                            except ValueError:
                                adds = 0
                            try:
                                diffs = int(del_str) if del_str else 0
                            except ValueError:
                                diffs = 0
                            if adds or diffs:
                                file_changes.append({'additions': adds, 'deletions': diffs})
                                lines_changed += adds + diffs
                    commits.append({
                        'hash': commit_hash,
                        'time': commit_time,
                        'files_changed': file_changes,
                        'lines_changed': lines_changed,
                        'file_count': len(file_changes)
                    })
                except (ValueError, OSError):
                    pass
        return commits
    except (subprocess.SubprocessError, FileNotFoundError):
        return []


def compute_substantive_progress_ratio_7d() -> Tuple[str, str]:
    """P2s: share of revive( commits that touch files other than ledger-only files."""
    ledger_only = {
        str(REPO_ROOT / 'autonomy/STATE.md'),
        str(REPO_ROOT / 'autonomy/BACKLOG.md'),
        str(REPO_ROOT / 'autonomy/METRICS.md'),
    }
    commits = compute_revive_commits_7d()
    if not commits:
        return "0", "no revive( commits in last 7 days"

    substantive = 0
    for commit in commits:
        try:
            result = subprocess.run(
                ['git', 'diff-tree', '--no-commit-id', '--name-only', '-r', commit['hash']],
                cwd=REPO_ROOT, capture_output=True, text=True, timeout=10
            )
            touched_files = result.stdout.strip().split('\n') if result.stdout.strip() else []
            is_substantive = False
            for f in touched_files:
                abs_path = str(REPO_ROOT / f) if not f.startswith('/') else f
                if abs_path not in ledger_only:
                    is_substantive = True
                    break
        except (subprocess.SubprocessError, FileNotFoundError):
            is_substantive = len(commit['files_changed']) > 0

        if is_substantive:
            substantive += 1

    ratio = substantive / len(commits) if commits else 0
    return f"{ratio:.2f}", f"{substantive}/{len(commits)} substantive commits (excl. STATE/BACKLOG/METRICS)"


def compute_commit_size_discipline() -> Tuple[str, str]:
    """P3: median files per revive( commit, % > 400 lines, % > 50 files."""
    commits = compute_revive_commits_7d()
    if not commits:
        return "unmeasured", "no revive( commits in last 7 days"

    file_counts = []
    large_line_commits = 0  # > 400 lines
    huge_file_commits = 0   # > 50 files

    for commit in commits:
        file_counts.append(commit['file_count'])
        if commit['lines_changed'] > 400:
            large_line_commits += 1
        if commit['file_count'] > 50:
            huge_file_commits += 1

    sorted_counts = sorted(file_counts)
    n = len(sorted_counts)
    if n % 2 == 1:
        median_files = sorted_counts[n // 2]
    else:
        median_files = (sorted_counts[n // 2 - 1] + sorted_counts[n // 2]) / 2

    total_commits = len(commits)
    pct_large_lines = (large_line_commits / total_commits) * 100 if total_commits else 0
    pct_huge_files = (huge_file_commits / total_commits) * 100 if total_commits else 0

    result = {
        "median_files": median_files,
        "pct_large": pct_large_lines,
        "pct_huge": pct_huge_files
    }
    detail = f"median {median_files} files/commit; {large_line_commits}/{total_commits} ({pct_large_lines:.0f}%) >400 lines; {huge_file_commits}/{total_commits} ({pct_huge_files:.0f}%) >50 files"
    return result, detail


def compute_alert_path_healthy() -> Tuple[str, str]:
    """Alert delivery path healthy - webhook configured (URL or file) and delivering."""
    hook = os.environ.get('MATTERMOST_WEBHOOK_URL') or os.path.expanduser('~/nim-watch/webhook')

    if not hook:
        return "unconfigured", "MATTERMOST_WEBHOOK_URL and ~/nim-watch/webhook both unset"

    # URL or file path both count as configured
    if is_url(hook):
        configured = True
        detail = "webhook URL configured"
    elif os.path.exists(hook):
        configured = True
        detail = "webhook file configured"
    else:
        return "unconfigured", f"webhook path {hook} does not exist"

    # Check last_alert file for recent delivery
    last_alert_file = STATE_DIR / "last_alert"
    if last_alert_file.exists():
        try:
            last_alert_ts = float(last_alert_file.read_text().strip())
            age_min = (time.time() - last_alert_ts) / 60
            if age_min < 1440:  # alert sent in last 24h
                return "healthy", f"{detail}, last alert {age_min:.0f} min ago"
        except Exception:
            pass
    return "configured_no_recent", f"{detail}, no alert in 24h"


def compute_auth_expiry_days() -> Tuple[str, str]:
    """L5: min days-to-expiry across providers with expiry field in auth.json."""
    auth_file = AUTH_FILE
    if not auth_file.exists():
        return 'no-expiry-data', 'auth.json not found'

    try:
        with open(auth_file) as f:
            auth_data = json.load(f)
    except (json.JSONDecodeError, IOError):
        return 'no-expiry-data', 'auth.json parse error'

    now_ms = datetime.now(timezone.utc).timestamp() * 1000
    expiry_days = []

    for provider_name, provider_data in auth_data.items():
        if isinstance(provider_data, dict) and 'expires' in provider_data:
            expires_ms = provider_data.get('expires')
            if isinstance(expires_ms, (int, float)) and expires_ms > now_ms:
                days_to_expiry = (expires_ms - now_ms) / 86400000.0
                expiry_days.append(days_to_expiry)

    if not expiry_days:
        return 'no-expiry-data', 'no providers with expiry field found'

    min_days = min(expiry_days)
    return f"{min_days:.1f}", f"min days to expiry: {min_days:.1f} across {len(expiry_days)} providers"


def compute_all_metrics() -> Dict[str, Any]:
    """Compute all metrics and return as dict."""
    runs = read_runs()
    heartbeat = read_heartbeat()
    crashes = read_crashes()

    coverage, cov_detail = compute_revival_coverage_24h(runs)
    fail_streak, fs_detail = compute_revival_fail_streak(runs, heartbeat)
    gap_max, gap_detail = compute_gap_max_24h(runs)
    budget_util, budget_detail = compute_budget_utilization(runs)
    hours_progress, hp_detail = compute_hours_since_progress(runs)
    progress_ratio, pr_detail = compute_runs_with_progress_ratio_7d(runs)
    goal_metrics, gm_detail = compute_goal_metrics_defined()
    mdd_success, mdd_detail = compute_mdd_supervisor_cycle_success_24h()
    alert_healthy, alert_detail = compute_alert_path_healthy()
    consecutive_healthy, ch_detail = compute_consecutive_healthy_runs()
    auth_expiry, ae_detail = compute_auth_expiry_days()
    p2s_ratio, p2s_detail = compute_substantive_progress_ratio_7d()
    p3_data, p3_detail = compute_commit_size_discipline()

    return {
        "revival_coverage_24h": {"value": coverage, "detail": cov_detail},
        "revival_fail_streak": {"value": fail_streak, "detail": fs_detail},
        "gap_max_24h": {"value": gap_max, "detail": gap_detail},
        "budget_utilization": {"value": budget_util, "detail": budget_detail},
        "hours_since_progress": {"value": hours_progress, "detail": hp_detail},
        "runs_with_progress_ratio_7d": {"value": progress_ratio, "detail": pr_detail},
        "goal_metrics_defined": {"value": goal_metrics, "detail": gm_detail},
        "mdd_supervisor_cycle_success_24h": {"value": mdd_success, "detail": mdd_detail},
        "alert_path_healthy": {"value": alert_healthy, "detail": alert_detail},
        "consecutive_healthy_runs": {"value": consecutive_healthy, "detail": ch_detail},
        "auth_expiry_days": {"value": auth_expiry, "detail": ae_detail},
        "substantive_progress_ratio_7d": {"value": p2s_ratio, "detail": p2s_detail},
        "commit_size_discipline": {"value": p3_data, "detail": p3_detail},
        "_meta": {
            "computed_at": datetime.now(timezone.utc).isoformat(),
            "runs_analyzed": len(runs),
            "crashes_analyzed": len(crashes),
        }
    }


def format_table(metrics: Dict) -> str:
    """Format as markdown table rows for STATE.md."""
    rows = []
    for key in [
        "revival_coverage_24h",
        "revival_fail_streak",
        "gap_max_24h",
        "budget_utilization",
        "hours_since_progress",
        "runs_with_progress_ratio_7d",
        "goal_metrics_defined",
        "mdd_supervisor_cycle_success_24h",
        "alert_path_healthy",
        "consecutive_healthy_runs",
        "auth_expiry_days"
    ]:
        m = metrics.get(key, {})
        val = m.get('value', 'unmeasured')
        detail = m.get('detail', '')
        rows.append(f"| {key} | {detail} | {val} |")
    return '\n'.join(rows)


def format_full_table(metrics: Dict) -> str:
    """Format as complete markdown table with headers."""
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    header = f"| metric | definition / source | {timestamp} |\n|---|---|---|"
    return header + '\n' + format_table(metrics)


def format_json(metrics: Dict) -> str:
    """Format as JSON."""
    return json.dumps(metrics, indent=2)


def get_metric_value(metrics: Dict, key: str) -> str:
    """Get a single metric value for status.sh integration."""
    m = metrics.get(key, {})
    return str(m.get('value', 'unmeasured'))


def append_metrics_history(metrics: Dict) -> None:
    """Append a metrics snapshot to the history file."""
    snapshot = {
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    for key, value in metrics.items():
        if key == "_meta":
            continue
        snapshot[key] = value.get('value')

    METRICS_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(METRICS_HISTORY_FILE, 'a') as f:
        f.write(json.dumps(snapshot) + '\n')


def compute_trends() -> Dict[str, Dict[str, Any]]:
    """Compute Δ24h and Δ7d trends for each metric from history."""
    if not METRICS_HISTORY_FILE.exists():
        return {}

    now = datetime.now(timezone.utc)
    cutoff_24h = now - timedelta(hours=24)
    cutoff_7d = now - timedelta(days=7)

    history = []
    with open(METRICS_HISTORY_FILE) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entry = json.loads(line)
                    ts = parse_ts(entry.get('ts', ''))
                    if ts:
                        entry['_dt'] = ts
                        history.append(entry)
                except json.JSONDecodeError:
                    pass

    if not history:
        return {}

    # Sort by timestamp
    history.sort(key=lambda x: x['_dt'])

    # Get latest entry
    latest = history[-1]

    # Find entries closest to (but before) each cutoff
    # We want the entry with the largest timestamp that's still <= cutoff
    entry_24h = None
    entry_7d = None
    for entry in history:
        if entry['_dt'] <= cutoff_24h:
            entry_24h = entry  # Keep updating; last one before cutoff wins
        if entry['_dt'] <= cutoff_7d:
            entry_7d = entry

    trends = {}
    metric_keys = [k for k in latest.keys() if k not in ('ts', '_dt')]
    for key in metric_keys:
        latest_val = latest.get(key)
        if latest_val is None:
            continue

        trend = {}
        if entry_24h and key in entry_24h and entry_24h[key] is not None:
            try:
                delta = float(latest_val) - float(entry_24h[key])
                trend['delta_24h'] = round(delta, 4)
            except (ValueError, TypeError):
                pass
        if entry_7d and key in entry_7d and entry_7d[key] is not None:
            try:
                delta = float(latest_val) - float(entry_7d[key])
                trend['delta_7d'] = round(delta, 4)
            except (ValueError, TypeError):
                pass

        if trend:
            trends[key] = trend

    return trends


def format_trends(trends: Dict) -> str:
    """Format trends for status.sh output."""
    if not trends:
        return "  trends: (insufficient history)\n"
    lines = ["  trends:"]
    for key, trend in sorted(trends.items()):
        parts = []
        if 'delta_24h' in trend:
            sign = '+' if trend['delta_24h'] > 0 else ''
            parts.append(f"Δ24h: {sign}{trend['delta_24h']}")
        if 'delta_7d' in trend:
            sign = '+' if trend['delta_7d'] > 0 else ''
            parts.append(f"Δ7d: {sign}{trend['delta_7d']}")
        if parts:
            lines.append(f"    {key}: {', '.join(parts)}")
    return '\n'.join(lines) + '\n'


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Compute autonomy metrics from real data')
    parser.add_argument('--format', choices=['json', 'table', 'state'], default='json',
                        help='Output format: json (default), table (markdown rows), state (full STATE.md table)')
    parser.add_argument('--update-state', action='store_true',
                        help='Update STATE.md metrics table in place')
    parser.add_argument('--collector', type=str, default=None,
                        help='Comma-separated list of metrics to compute (e.g., L3,L4,L5)')
    args = parser.parse_args()

    # Allow ledger path override via environment variable
    global STATE_DIR, RUNS_FILE
    ledger_path = os.environ.get('SC_REVIVE_STATE') or str(STATE_DIR)
    STATE_DIR = Path(ledger_path)
    RUNS_FILE = STATE_DIR / "runs.jsonl"

    metrics = compute_all_metrics()

    # Append to history (unless collector-only run)
    if not args.collector:
        append_metrics_history(metrics)

    # Filter by collector if specified
    if args.collector:
        collector_map = {
            'L3': 'gap_max_24h',
            'L4': 'budget_utilization',
            'L5': 'auth_expiry_days',
            'P2s': 'substantive_progress_ratio_7d',
            'P3': 'commit_size_discipline',
        }
        requested = [c.strip() for c in args.collector.split(',')]
        metric_keys = [collector_map[c] for c in requested if c in collector_map]
        metrics = {k: v for k, v in metrics.items() if k in metric_keys}

    if args.update_state:
        state_file = REPO_ROOT / "autonomy/STATE.md"
        with open(state_file) as f:
            content = f.read()

        new_rows = format_table(metrics)
        lines = content.split('\n')
        in_table = False
        header_row = -1
        separator_row = -1
        data_start = -1
        data_end = -1

        for i, line in enumerate(lines):
            if line.strip().startswith('| metric | definition / source'):
                header_row = i
                in_table = True
            elif in_table and line.strip().startswith('|---'):
                separator_row = i
            elif in_table and line.strip().startswith('|') and data_start == -1:
                data_start = i
            elif in_table and line.strip().startswith('|'):
                continue
            elif in_table and not line.strip().startswith('|'):
                data_end = i
                break

        if header_row >= 0 and separator_row >= 0 and data_start >= 0 and data_end >= 0:
            # Update header timestamp
            timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
            lines[header_row] = f"| metric | definition / source | {timestamp} |"
            new_lines = lines[:data_start] + new_rows.split('\n') + lines[data_end:]
            with open(state_file, 'w') as f:
                f.write('\n'.join(new_lines))
            print("STATE.md metrics table updated", file=sys.stderr)
        else:
            print(f"Could not locate metrics table boundaries: header={header_row}, sep={separator_row}, data_start={data_start}, data_end={data_end}", file=sys.stderr)
            sys.exit(1)
    elif args.format == 'table':
        print(format_table(metrics))
    elif args.format == 'state':
        print(format_full_table(metrics))
    else:
        print(format_json(metrics))


if __name__ == '__main__':
    main()