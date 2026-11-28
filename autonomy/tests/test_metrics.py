#!/usr/bin/env python3
"""
Unit tests for autonomy/metrics.py design-review fixes.

Tests the five key fixes from the design review:
1. URL handling - is_url() function and webhook path checking
2. Coverage denominator = hours with attempts (not total 24h)
3. Whole-repo revive( scan - git log searches entire history for revive( commits
4. Safe bool compare - progress == True (not truthy)
5. Computed goal_metrics_defined/mdd - metric calculation logic
"""

import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock, mock_open

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import metrics


class TestIsUrl:
    """Test URL detection (Fix #1: URL handling)."""

    def test_http_urls_are_detected(self):
        assert metrics.is_url("http://example.com") is True
        assert metrics.is_url("http://example.com/path") is True
        assert metrics.is_url("http://localhost:8080") is True

    def test_https_urls_are_detected(self):
        assert metrics.is_url("https://example.com") is True
        assert metrics.is_url("https://api.example.com/webhook") is True

    def test_file_paths_are_not_urls(self):
        assert metrics.is_url("/home/user/webhook") is False
        assert metrics.is_url("~/nim-watch/webhook") is False
        assert metrics.is_url("relative/path") is False
        assert metrics.is_url("./webhook") is False

    def test_non_url_strings_are_rejected(self):
        assert metrics.is_url("not-a-url") is False
        assert metrics.is_url("") is False
        assert metrics.is_url("ftp://example.com") is False  # not http/https


class TestRevivalCoverage24h:
    """Test revival coverage calculation (Fix #2: denominator = hours with attempts)."""

    def make_run(self, ts_str: str, result: str = "ok", **kwargs) -> dict:
        """Helper to create a run dict."""
        base = {"ts": ts_str, "result": result}
        base.update(kwargs)
        return base

    def test_coverage_counts_hours_with_attempts_not_total_24h(self):
        """Coverage should be hours_with_ok / hours_with_attempts, not hours_with_ok / 24."""
        now = datetime.now(timezone.utc)
        # Only 2 hours have attempts in the last 24h
        runs = [
            self.make_run((now - timedelta(hours=1)).isoformat(), "ok"),
            self.make_run((now - timedelta(hours=1, minutes=30)).isoformat(), "failed"),
            self.make_run((now - timedelta(hours=2)).isoformat(), "ok"),
        ]
        coverage, detail = metrics.compute_revival_coverage_24h(runs)
        # 2 hours with attempts, both have ok runs = 1.0
        assert coverage == 1.0
        assert "2h ok / 2h with attempts" in detail

    def test_coverage_partial_ok_hours(self):
        """When only some attempt-hours have ok runs."""
        now = datetime.now(timezone.utc)
        runs = [
            self.make_run((now - timedelta(hours=1)).isoformat(), "ok"),
            self.make_run((now - timedelta(hours=2)).isoformat(), "failed"),
            self.make_run((now - timedelta(hours=3)).isoformat(), "failed"),
        ]
        coverage, detail = metrics.compute_revival_coverage_24h(runs)
        # 3 hours with attempts, 1 has ok = 0.33
        assert coverage == 0.33
        assert "1h ok / 3h with attempts" in detail

    def test_coverage_no_runs_returns_zero(self):
        """No runs in 24h returns 0 coverage."""
        runs = []
        coverage, detail = metrics.compute_revival_coverage_24h(runs)
        assert coverage == 0.0
        assert "no runs in last 24h" in detail

    def test_coverage_ignores_runs_older_than_24h(self):
        """Runs older than 24h should not affect coverage."""
        now = datetime.now(timezone.utc)
        runs = [
            self.make_run((now - timedelta(hours=1)).isoformat(), "ok"),
            self.make_run((now - timedelta(hours=25)).isoformat(), "ok"),  # older than 24h
            self.make_run((now - timedelta(hours=26)).isoformat(), "failed"),
        ]
        coverage, detail = metrics.compute_revival_coverage_24h(runs)
        # Only 1 hour with attempts in last 24h
        assert coverage == 1.0
        assert "1h ok / 1h with attempts" in detail


class TestHoursSinceProgress:
    """Test hours since progress calculation (Fix #3: whole-repo revive( scan)."""

    @patch("metrics.subprocess.run")
    def test_finds_revive_commits_at_start_of_message(self, mock_run):
        """Should find revive( commits at start of message (after strip)."""
        now_ts = int(time.time())
        mock_run.return_value = MagicMock(
            stdout=f"abc123 {now_ts} revive(20261128T0600Z): fixed metrics\n"
                   f"def456 {now_ts - 3600} feat: something else\n"
                   f"ghi789 {now_ts - 7200} revive(20261127T0600Z): another fix",
            stderr="",
            returncode=0
        )
        hours, detail = metrics.compute_hours_since_progress([])
        # Should find the most recent revive( commit
        assert hours == "~0"
        assert "revive(20261128T0600Z)" in detail

    @patch("metrics.subprocess.run")
    def test_only_matches_revive_prefix_pattern(self, mock_run):
        """Should only match commits starting with 'revive(' not containing it elsewhere."""
        now_ts = int(time.time())
        mock_run.return_value = MagicMock(
            stdout=f"abc123 {now_ts} fix: something about revive(20261128T0600Z) in middle\n"
                   f"def456 {now_ts - 3600} revive(20261127T0600Z): correct prefix",
            stderr="",
            returncode=0
        )
        hours, detail = metrics.compute_hours_since_progress([])
        # Should only match the one with revive( at the start
        assert "revive(20261127T0600Z)" in detail

    @patch("metrics.subprocess.run")
    def test_returns_unmeasured_when_no_revive_commits(self, mock_run):
        """Should return unmeasured when no autonomous commits found."""
        now_ts = int(time.time())
        mock_run.return_value = MagicMock(
            stdout=f"abc123 {now_ts} feat: normal commit\n"
                   f"def456 {now_ts - 3600} fix: another normal commit",
            stderr="",
            returncode=0
        )
        hours, detail = metrics.compute_hours_since_progress([])
        assert hours == "unmeasured"
        assert "no autonomous revive( commits" in detail

    @patch("metrics.subprocess.run")
    def test_handles_git_errors_gracefully(self, mock_run):
        """Should return unmeasured when git fails."""
        mock_run.side_effect = FileNotFoundError("git not found")
        hours, detail = metrics.compute_hours_since_progress([])
        assert hours == "unmeasured"
        assert "git not available" in detail


class TestRunsWithProgressRatio:
    """Test progress ratio calculation (Fix #4: safe bool compare)."""

    def make_run(self, progress_val, **kwargs) -> dict:
        """Helper to create a run with specific progress value."""
        base = {"ts": datetime.now(timezone.utc).isoformat(), "progress": progress_val}
        base.update(kwargs)
        return base

    def test_counts_only_true_not_truthy(self):
        """Should count only progress == True, not truthy values."""
        runs = [
            self.make_run(True),      # Should count
            self.make_run(False),     # Should not count
            self.make_run(1),         # Truthy but not True - should NOT count
            self.make_run("yes"),     # Truthy but not True - should NOT count
            self.make_run(None),      # Falsy - should not count
            self.make_run({}),        # Truthy but not True - should NOT count
        ]
        ratio, detail = metrics.compute_runs_with_progress_ratio_7d(runs)
        # Only 1 out of 6 has progress == True
        assert ratio == "0.17"
        assert "1/6 runs had progress" in detail

    def test_handles_missing_progress_key(self):
        """Should handle runs without progress key gracefully."""
        runs = [
            self.make_run(True),
            {"ts": datetime.now(timezone.utc).isoformat()},  # no progress key
        ]
        ratio, detail = metrics.compute_runs_with_progress_ratio_7d(runs)
        # 1 out of 2 has progress == True (missing key returns None != True)
        assert ratio == "0.50"
        assert "1/2 runs had progress" in detail


class TestGoalMetricsDefined:
    """Test goal_metrics_defined calculation (Fix #5: computed metric)."""

    @patch("builtins.open", new_callable=mock_open, read_data="""# STATE

## Metrics

| metric | definition / source | value |
|---|---|---|
| revival_coverage_24h | runs.jsonl — hours with ok / hours with attempts | 1.0 |
| revival_fail_streak | heartbeat | 0 |
| hours_since_progress | git log — revive( commits | ~0 |
| runs_with_progress_ratio_7d | runs.jsonl — progress == True | 0.12 |
| goal_metrics_defined | STATE.md table parsing | 0/7 |
| mdd_supervisor_cycle_success_24h | MDD logs | unmeasured |
| alert_path_healthy | webhook configured + recent alert | configured_no_recent |
""")
    def test_parses_state_md_table_correctly(self, mock_file):
        """Should parse STATE.md table and count rows with source+target."""
        result, detail = metrics.compute_goal_metrics_defined()
        # 3 rows have '—' in definition and non-unmeasured value
        # revival_coverage_24h, hours_since_progress, runs_with_progress_ratio_7d
        assert "3/7" in result

    @patch("builtins.open", new_callable=mock_open, read_data="""# STATE

## Metrics

| metric | definition / source | value |
|---|---|---|
| metric_a | source — something | 1.0 |
| metric_b | source — something | unmeasured |
| metric_c | no source here | 2.0 |
""")
    def test_counts_unmeasured_as_missing_target(self, mock_file):
        """Rows with 'unmeasured' value should not count as having target."""
        result, detail = metrics.compute_goal_metrics_defined()
        # Only metric_a has both source (—) and non-unmeasured value
        assert "1/3" in result


class TestMddSupervisorCycleSuccess:
    """Test MDD supervisor cycle success metric."""

    @patch("metrics.Path.home")
    def test_returns_unmeasured_when_log_dir_missing(self, mock_home):
        """Should return unmeasured when MDD log file doesn't exist (legacy MDD stopped)."""
        # Mock chained path: Path.home() / ".local/share/mdd" / "logs" / "supervisor.log"
        mock_log_file = MagicMock(spec=Path)
        mock_log_file.exists.return_value = False
        mock_logs_dir = MagicMock(spec=Path)
        mock_logs_dir.__truediv__.return_value = mock_log_file
        mock_mdd_dir = MagicMock(spec=Path)
        mock_mdd_dir.__truediv__.return_value = mock_logs_dir
        mock_home.return_value.__truediv__.return_value = mock_mdd_dir

        result, detail = metrics.compute_mdd_supervisor_cycle_success_24h()
        assert result == "unmeasured"
        # Code checks supervisor_log.exists(), not directory - when stopped, log not found is correct
        assert "MDD supervisor log not found" in detail

    @patch("metrics.Path.home")
    @patch("builtins.open", new_callable=mock_open, read_data="2026-11-28T10:00:00Z [supervisor] starting cycle #1\n2026-11-28T10:01:00Z [supervisor] finished cycle #1 rc=0\n2026-11-28T10:02:00Z [supervisor] starting cycle #2\n2026-11-28T10:03:00Z [supervisor] finished cycle #2 rc=1\n")
    def test_computes_success_rate_from_logs(self, mock_open, mock_home):
        """Should compute success rate from supervisor.log (legacy MDD stopped)."""
        # Mock chained path: Path.home() / ".local/share/mdd" / "logs" / "supervisor.log"
        mock_log_file = MagicMock(spec=Path)
        mock_log_file.exists.return_value = True
        mock_logs_dir = MagicMock(spec=Path)
        mock_logs_dir.__truediv__.return_value = mock_log_file
        mock_mdd_dir = MagicMock(spec=Path)
        mock_mdd_dir.__truediv__.return_value = mock_logs_dir
        mock_log_file.stat.return_value = MagicMock(st_mtime=time.time())
        mock_home.return_value.__truediv__.return_value = mock_mdd_dir

        result, detail = metrics.compute_mdd_supervisor_cycle_success_24h()
        # 2 cycles: 1 ok (rc=0), 1 failed (rc=1) -> 0.50
        assert result == "0.50"
        assert "1/2 cycles ok" in detail


class TestAlertPathHealthy:
    """Test alert path health metric (Fix #1: URL handling)."""

    @patch.dict(os.environ, {}, clear=True)
    @patch("metrics.os.path.exists", return_value=False)
    @patch("metrics.os.path.expanduser", return_value="/home/user/nim-watch/webhook")
    def test_unconfigured_when_no_webhook(self, mock_expanduser, mock_exists):
        """Should return unconfigured when no webhook URL or file."""
        result, detail = metrics.compute_alert_path_healthy()
        assert result == "unconfigured"
        assert "does not exist" in detail

    @patch.dict(os.environ, {"MATTERMOST_WEBHOOK_URL": "https://hooks.example.com/webhook"})
    @patch("metrics.STATE_DIR", Path("/tmp/state"))
    @patch("metrics.Path.exists")
    @patch("metrics.Path.read_text")
    def test_healthy_when_url_configured_and_recent_alert(self, mock_read_text, mock_exists):
        """Should return healthy when URL configured and alert sent recently."""
        mock_exists.return_value = True
        mock_read_text.return_value = str(time.time() - 600)  # 10 min ago
        result, detail = metrics.compute_alert_path_healthy()
        assert result == "healthy"
        assert "webhook URL configured" in detail
        assert "last alert" in detail

    @patch.dict(os.environ, {"MATTERMOST_WEBHOOK_URL": "https://hooks.example.com/webhook"})
    @patch("metrics.STATE_DIR", Path("/tmp/state"))
    @patch("metrics.Path.exists", return_value=False)
    def test_configured_no_recent_when_url_but_no_alert(self, mock_exists):
        """Should return configured_no_recent when URL exists but no recent alert."""
        result, detail = metrics.compute_alert_path_healthy()
        assert result == "configured_no_recent"
        assert "webhook URL configured" in detail
        assert "no alert in 24h" in detail

    @patch.dict(os.environ, {}, clear=True)
    @patch("metrics.os.path.exists", return_value=True)
    @patch("metrics.os.path.expanduser", return_value="/home/user/nim-watch/webhook")
    @patch("metrics.STATE_DIR", Path("/tmp/state"))
    @patch("metrics.Path.exists", return_value=False)
    def test_file_webhook_configured(self, mock_state_exists, mock_expanduser, mock_exists):
        """Should detect file-based webhook configuration."""
        result, detail = metrics.compute_alert_path_healthy()
        assert result == "configured_no_recent"
        assert "webhook file configured" in detail


class TestIntegration:
    """Integration tests for compute_all_metrics."""

    @patch("metrics.subprocess.run")
    @patch("metrics.read_runs")
    @patch("metrics.read_heartbeat")
    @patch("metrics.read_crashes")
    def test_compute_all_returns_all_seven_metrics(self, mock_crashes, mock_heartbeat, mock_runs, mock_git):
        """compute_all_metrics should return all 7 metrics."""
        mock_runs.return_value = [
            {"ts": datetime.now(timezone.utc).isoformat(), "result": "ok", "progress": True}
        ]
        mock_heartbeat.return_value = {"consecutive_fail": 0}
        mock_crashes.return_value = []
        mock_git.return_value = MagicMock(stdout="", stderr="", returncode=0)

        result = metrics.compute_all_metrics()

        assert "revival_coverage_24h" in result
        assert "revival_fail_streak" in result
        assert "hours_since_progress" in result
        assert "runs_with_progress_ratio_7d" in result
        assert "goal_metrics_defined" in result
        assert "mdd_supervisor_cycle_success_24h" in result
        assert "alert_path_healthy" in result
        assert "_meta" in result


class TestFormatOutput:
    """Test output formatting functions."""

    def test_format_table_returns_markdown_rows(self):
        """format_table should return markdown table rows (10 metrics now)."""
        metrics_dict = {
            "revival_coverage_24h": {"value": 1.0, "detail": "1h ok / 1h with attempts"},
            "revival_fail_streak": {"value": 0, "detail": "heartbeat: 0"},
            "gap_max_24h": {"value": 15.5, "detail": "max gap: 15.5 min"},
            "budget_utilization": {"value": {"latest": 0.25, "mean": 0.20}, "detail": "latest: 0.25"},
            "hours_since_progress": {"value": "~0", "detail": "last: revive(...) at ..."},
            "runs_with_progress_ratio_7d": {"value": "0.12", "detail": "2/17 runs had progress"},
            "goal_metrics_defined": {"value": "4/7", "detail": "parsed from STATE.md"},
            "mdd_supervisor_cycle_success_24h": {"value": "unmeasured", "detail": "MDD supervisor log not found"},
            "alert_path_healthy": {"value": "configured_no_recent", "detail": "webhook file configured"},
            "consecutive_healthy_runs": {"value": "5", "detail": "target: >=7 consecutive HEALTHY"},
        }
        table = metrics.format_table(metrics_dict)
        lines = table.strip().split('\n')
        assert len(lines) == 10  # 10 metrics including gap_max_24h and budget_utilization
        assert all(line.startswith('| ') for line in lines)

    def test_format_full_table_includes_headers(self):
        """format_full_table should include markdown headers."""
        metrics_dict = {
            "revival_coverage_24h": {"value": 1.0, "detail": "test"},
            "revival_fail_streak": {"value": 0, "detail": "test"},
            "hours_since_progress": {"value": "~0", "detail": "test"},
            "runs_with_progress_ratio_7d": {"value": "0.12", "detail": "test"},
            "goal_metrics_defined": {"value": "4/7", "detail": "test"},
            "mdd_supervisor_cycle_success_24h": {"value": "unmeasured", "detail": "test"},
            "alert_path_healthy": {"value": "configured_no_recent", "detail": "test"},
        }
        full = metrics.format_full_table(metrics_dict)
        assert full.startswith("| metric | definition / source |")
        assert "|---|---|---|" in full


class TestParseTimestamp:
    """Test timestamp parsing helper."""

    def test_parses_iso_format_with_z(self):
        ts = "2026-11-28T06:05:15Z"
        dt = metrics.parse_ts(ts)
        assert dt is not None
        assert dt.year == 2026
        assert dt.month == 11
        assert dt.day == 28
        assert dt.hour == 6
        assert dt.minute == 5
        assert dt.second == 15
        assert dt.tzinfo == timezone.utc

    def test_parses_iso_format_with_offset(self):
        ts = "2026-11-28T06:05:15+00:00"
        dt = metrics.parse_ts(ts)
        assert dt is not None
        assert dt.tzinfo == timezone.utc

    def test_returns_none_for_invalid(self):
        assert metrics.parse_ts("not-a-timestamp") is None
        assert metrics.parse_ts("") is None
        assert metrics.parse_ts(None) is None



class TestMetricsHistory:
    """Test metrics history and trends functionality."""

    def test_append_metrics_history_creates_file(self, tmp_path):
        """append_metrics_history should create the history file with a snapshot."""
        # Override the history file path
        original_path = metrics.METRICS_HISTORY_FILE
        metrics.METRICS_HISTORY_FILE = tmp_path / "metrics_history.jsonl"
        
        test_metrics = {
            "revival_coverage_24h": {"value": 1.0, "detail": "test"},
            "revival_fail_streak": {"value": 0, "detail": "test"},
            "_meta": {"computed_at": "2026-11-28T00:00:00Z", "runs_analyzed": 10},
        }
        
        metrics.append_metrics_history(test_metrics)
        
        # Verify file exists and has content
        assert metrics.METRICS_HISTORY_FILE.exists()
        with open(metrics.METRICS_HISTORY_FILE) as f:
            lines = f.readlines()
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert "ts" in entry
        assert entry["revival_coverage_24h"] == 1.0
        assert entry["revival_fail_streak"] == 0
        assert "_meta" not in entry  # _meta should be excluded
        
        # Restore
        metrics.METRICS_HISTORY_FILE = original_path

    def test_append_metrics_history_appends(self, tmp_path):
        """Multiple calls should append to the same file."""
        original_path = metrics.METRICS_HISTORY_FILE
        metrics.METRICS_HISTORY_FILE = tmp_path / "metrics_history.jsonl"
        
        metrics.append_metrics_history({"metric_a": {"value": 1}, "_meta": {}})
        metrics.append_metrics_history({"metric_a": {"value": 2}, "_meta": {}})
        
        with open(metrics.METRICS_HISTORY_FILE) as f:
            lines = f.readlines()
        assert len(lines) == 2
        entry1 = json.loads(lines[0])
        entry2 = json.loads(lines[1])
        assert entry1["metric_a"] == 1
        assert entry2["metric_a"] == 2
        
        metrics.METRICS_HISTORY_FILE = original_path

    def test_compute_trends_empty_history(self, tmp_path):
        """compute_trends should return empty dict when no history file."""
        original_path = metrics.METRICS_HISTORY_FILE
        metrics.METRICS_HISTORY_FILE = tmp_path / "nonexistent.jsonl"
        
        trends = metrics.compute_trends()
        assert trends == {}
        
        metrics.METRICS_HISTORY_FILE = original_path

    def test_compute_trends_insufficient_data(self, tmp_path):
        """compute_trends should return empty dict when only current entry exists."""
        original_path = metrics.METRICS_HISTORY_FILE
        metrics.METRICS_HISTORY_FILE = tmp_path / "metrics_history.jsonl"
        
        # Write only current entry
        with open(metrics.METRICS_HISTORY_FILE, 'w') as f:
            f.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "metric_a": 1.0}) + "\n")
        
        trends = metrics.compute_trends()
        assert trends == {}
        
        metrics.METRICS_HISTORY_FILE = original_path

    def test_compute_trends_24h_delta(self, tmp_path):
        """compute_trends should compute Δ24h when history has old entry."""
        original_path = metrics.METRICS_HISTORY_FILE
        metrics.METRICS_HISTORY_FILE = tmp_path / "metrics_history.jsonl"
        
        now = datetime.now(timezone.utc)
        old_ts = (now - timedelta(hours=25)).isoformat()
        current_ts = now.isoformat()
        
        with open(metrics.METRICS_HISTORY_FILE, 'w') as f:
            f.write(json.dumps({"ts": old_ts, "metric_a": 1.0, "metric_b": 5}) + "\n")
            f.write(json.dumps({"ts": current_ts, "metric_a": 2.0, "metric_b": 3}) + "\n")
        
        trends = metrics.compute_trends()
        assert "metric_a" in trends
        assert trends["metric_a"]["delta_24h"] == 1.0  # 2.0 - 1.0
        assert "metric_b" in trends
        assert trends["metric_b"]["delta_24h"] == -2.0  # 3 - 5
        
        metrics.METRICS_HISTORY_FILE = original_path

    def test_compute_trends_7d_delta(self, tmp_path):
        """compute_trends should compute Δ7d when history has week-old entry."""
        original_path = metrics.METRICS_HISTORY_FILE
        metrics.METRICS_HISTORY_FILE = tmp_path / "metrics_history.jsonl"
        
        now = datetime.now(timezone.utc)
        old_ts_24h = (now - timedelta(hours=25)).isoformat()  # 25h ago - for 24h delta
        old_ts_7d = (now - timedelta(days=8)).isoformat()     # 8d ago - for 7d delta
        current_ts = now.isoformat()
        
        with open(metrics.METRICS_HISTORY_FILE, 'w') as f:
            f.write(json.dumps({"ts": old_ts_7d, "metric_a": 10.0}) + "\n")
            f.write(json.dumps({"ts": old_ts_24h, "metric_a": 12.0}) + "\n")
            f.write(json.dumps({"ts": current_ts, "metric_a": 15.0}) + "\n")
        
        trends = metrics.compute_trends()
        assert "metric_a" in trends
        assert trends["metric_a"]["delta_24h"] == 3.0   # 15.0 - 12.0 (from 25h ago)
        assert trends["metric_a"]["delta_7d"] == 5.0    # 15.0 - 10.0 (from 8d ago)
        
        metrics.METRICS_HISTORY_FILE = original_path

    def test_compute_trends_skips_non_numeric(self, tmp_path):
        """compute_trends should skip non-numeric values like strings."""
        original_path = metrics.METRICS_HISTORY_FILE
        metrics.METRICS_HISTORY_FILE = tmp_path / "metrics_history.jsonl"
        
        now = datetime.now(timezone.utc)
        old_ts = (now - timedelta(hours=25)).isoformat()
        current_ts = now.isoformat()
        
        with open(metrics.METRICS_HISTORY_FILE, 'w') as f:
            f.write(json.dumps({"ts": old_ts, "metric_a": 1.0, "metric_b": "unmeasured"}) + "\n")
            f.write(json.dumps({"ts": current_ts, "metric_a": 2.0, "metric_b": "healthy"}) + "\n")
        
        trends = metrics.compute_trends()
        assert "metric_a" in trends
        assert "metric_b" not in trends  # String values should be skipped
        
        metrics.METRICS_HISTORY_FILE = original_path


class TestFormatTrends:
    """Test format_trends output."""

    def test_format_trends_empty(self):
        """format_trends should return placeholder for empty trends."""
        result = metrics.format_trends({})
        assert "insufficient history" in result

    def test_format_trends_with_deltas(self):
        """format_trends should format deltas with signs."""
        trends = {
            "metric_a": {"delta_24h": 0.5, "delta_7d": -1.2},
            "metric_b": {"delta_24h": -0.3},
        }
        result = metrics.format_trends(trends)
        assert "Δ24h: +0.5" in result
        assert "Δ7d: -1.2" in result
        assert "Δ24h: -0.3" in result



if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])