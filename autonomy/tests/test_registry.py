#!/usr/bin/env python3
"""Unit tests for autonomy/registry.py metrics registry loader."""

import sys
import json
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import registry
import metrics


class TestLoaderGoodYaml:
    """Tests for loading valid registry YAML files."""

    def test_load_valid_registry(self):
        """Should load a valid registry file without errors."""
        yaml_content = """
metrics:
  - id: test_metric
    question: is it working?
    formula: success / total
    source: test_source
    collector: test_collector
    target: "> 0.5"
    status: automated
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            metrics, errors = registry.load_registry(Path(f.name))

        Path(f.name).unlink()
        assert len(errors) == 0
        assert len(metrics) == 1
        assert metrics[0]['id'] == 'test_metric'

    def test_load_multiple_metrics(self):
        """Should load multiple valid metrics."""
        yaml_content = """
metrics:
  - id: metric_one
    question: first metric
    formula: a / b
    source: src1
    collector: c1
    target: "> 0.5"
    status: defined
  - id: metric_two
    question: second metric
    formula: x / y
    source: src2
    collector: c2
    target: "< 0.9"
    status: automated
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            metrics, errors = registry.load_registry(Path(f.name))

        Path(f.name).unlink()
        assert len(errors) == 0
        assert len(metrics) == 2

    def test_load_registry_with_all_allowed_statuses(self):
        """Should accept all allowed statuses (automated, defined, idea)."""
        yaml_content = """
metrics:
  - id: auto_metric
    question: auto
    formula: a
    source: s
    collector: c
    target: "1"
    status: automated
  - id: defined_metric
    question: defined
    formula: a
    source: s
    collector: c
    target: "1"
    status: defined
  - id: idea_metric
    question: idea
    formula: a
    source: s
    collector: c
    target: "1"
    status: idea
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            metrics, errors = registry.load_registry(Path(f.name))

        Path(f.name).unlink()
        assert len(errors) == 0
        assert len(metrics) == 3


class TestLoaderBadYaml:
    """Tests for loading invalid registry YAML files."""

    def test_load_missing_file(self):
        """Should return error when registry file doesn't exist."""
        metrics, errors = registry.load_registry(Path('/nonexistent/path.yaml'))
        assert len(metrics) == 0
        assert len(errors) == 1
        assert 'not found' in errors[0]

    def test_load_malformed_yaml(self):
        """Should return error for malformed YAML syntax."""
        yaml_content = """
metrics:
  - id: broken
    question: oops
    invalid_yaml: [unclosed
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            metrics, errors = registry.load_registry(Path(f.name))

        Path(f.name).unlink()
        assert len(errors) > 0
        assert any('YAML' in e or 'parsing' in e or 'mapping' in e.lower() for e in errors)

    def test_load_missing_metrics_key(self):
        """Should return error when 'metrics' key is missing."""
        yaml_content = """
other_key:
  - id: thing
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            metrics, errors = registry.load_registry(Path(f.name))

        Path(f.name).unlink()
        assert len(errors) == 1
        assert 'metrics' in errors[0]

    def test_load_metrics_not_a_list(self):
        """Should return error when 'metrics' is not a list."""
        yaml_content = """
metrics: "not a list"
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            metrics, errors = registry.load_registry(Path(f.name))

        Path(f.name).unlink()
        assert len(errors) == 1
        assert 'must be a list' in errors[0]

    def test_load_duplicate_ids(self):
        """Should report duplicate metric IDs as errors."""
        yaml_content = """
metrics:
  - id: duplicate_id
    question: first
    formula: a
    source: s
    collector: c
    target: 1
    status: automated
  - id: duplicate_id
    question: second
    formula: b
    source: s
    collector: c
    target: 1
    status: automated
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            metrics, errors = registry.load_registry(Path(f.name))

        Path(f.name).unlink()
        assert len(errors) == 1
        assert 'Duplicate' in errors[0]

    def test_load_invalid_status(self):
        """Should report invalid status values as errors."""
        yaml_content = """
metrics:
  - id: bad_status
    question: test
    formula: a
    source: s
    collector: c
    target: 1
    status: invalid_status
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            metrics, errors = registry.load_registry(Path(f.name))

        Path(f.name).unlink()
        assert len(errors) == 1
        assert 'invalid status' in errors[0].lower()

    def test_load_missing_required_fields(self):
        """Should report missing required fields as errors."""
        yaml_content = """
metrics:
  - id: incomplete
    question: missing other fields
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            metrics, errors = registry.load_registry(Path(f.name))

        Path(f.name).unlink()
        assert len(errors) > 0
        # Should report multiple missing fields
        error_str = ' '.join(errors)
        assert 'formula' in error_str or 'source' in error_str or 'status' in error_str


class TestGetMetricById:
    """Tests for retrieving specific metrics by ID."""

    def test_get_existing_metric(self):
        """Should return metric when ID exists."""
        yaml_content = """
metrics:
  - id: find_me
    question: test
    formula: a
    source: s
    collector: c
    target: 1
    status: defined
  - id: other
    question: other
    formula: b
    source: s
    collector: c
    target: 1
    status: defined
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            result = registry.get_metric_by_id('find_me', Path(f.name))

        Path(f.name).unlink()
        assert result is not None
        assert result['id'] == 'find_me'

    def test_get_nonexistent_metric(self):
        """Should return None when ID not found."""
        yaml_content = """
metrics:
  - id: exists
    question: test
    formula: a
    source: s
    collector: c
    target: 1
    status: defined
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            result = registry.get_metric_by_id('not_exists', Path(f.name))

        Path(f.name).unlink()
        assert result is None


class TestRealRegistry:
    """Tests using the actual registry.yaml file."""

    def test_load_actual_registry(self):
        """Should successfully load the actual autonomy/registry.yaml."""
        registry_path = Path(__file__).parent.parent / 'registry.yaml'
        metrics, errors = registry.load_registry(registry_path)

        assert len(errors) == 0, f"Errors loading registry: {errors}"
        assert len(metrics) == 5  # L3, L4, P2s, P3

    def test_actual_registry_has_expected_ids(self):
        """Should find gap_max_24h and budget_utilization in actual registry."""
        registry_path = Path(__file__).parent.parent / 'registry.yaml'
        metrics, errors = registry.load_registry(registry_path)

        ids = [m['id'] for m in metrics]
        assert 'gap_max_24h' in ids
        assert 'budget_utilization' in ids
        assert 'substantive_progress_ratio_7d' in ids  # P2s
        assert 'commit_size_discipline' in ids  # P3

    def test_actual_registry_statuses_are_defined(self):
        """Should confirm both L3 and L4 have 'defined' status."""
        registry_path = Path(__file__).parent.parent / 'registry.yaml'
        metrics, errors = registry.load_registry(registry_path)

        for m in metrics:
            if m['id'] in ('gap_max_24h', 'budget_utilization', 'commit_size_discipline'):
                assert m['status'] == 'defined', f"{m['id']} should be defined"
            elif m['id'] == 'substantive_progress_ratio_7d':
                assert m['status'] == 'automated', "P2s should be automated per METRICS.md"


class TestL3GapMax24h:
    """Tests for L3 (gap_max_24h) computation on fixture ledger lines."""

    def make_run(self, ts_str: str, result: str = 'ok', smoke: int = 0, **kwargs):
        """Helper to create a run dict."""
        base = {'ts': ts_str, 'result': result, 'smoke': smoke}
        base.update(kwargs)
        return base

    def test_l3_with_empty_ledger(self):
        """L3 should return 0.0 for empty ledger."""
        gap, detail = metrics.compute_gap_max_24h([])
        assert gap == 0.0
        assert 'fewer than 2 ok runs' in detail

    def test_l3_with_single_ok_run(self):
        """L3 should return 0.0 for single ok run (need at least 2 for gap)."""
        runs = [self.make_run('2026-11-28T05:00:00Z', 'ok')]
        gap, detail = metrics.compute_gap_max_24h(runs)
        assert gap == 0.0

    def test_l3_with_two_ok_runs(self):
        """L3 should compute gap between 2 ok runs correctly."""
        now = datetime.now(timezone.utc)
        run1 = self.make_run((now - timedelta(minutes=30)).isoformat().replace('+00:00', 'Z'), 'ok')
        run2 = self.make_run((now - timedelta(minutes=10)).isoformat().replace('+00:00', 'Z'), 'ok')
        gap, detail = metrics.compute_gap_max_24h([run1, run2])
        assert gap == 20.0  # 30 - 10 = 20 minutes gap
        assert 'max gap' in detail

    def test_l3_ignores_non_ok_runs(self):
        """L3 should only consider result==ok runs."""
        now = datetime.now(timezone.utc)
        runs = [
            self.make_run((now - timedelta(minutes=60)).isoformat().replace('+00:00', 'Z'), 'stopped_by_operator'),
            self.make_run((now - timedelta(minutes=30)).isoformat().replace('+00:00', 'Z'), 'ok'),
            self.make_run((now - timedelta(minutes=5)).isoformat().replace('+00:00', 'Z'), 'failed'),
            self.make_run(now.isoformat().replace('+00:00', 'Z'), 'ok'),
        ]
        gap, detail = metrics.compute_gap_max_24h(runs)
        # Only 2 ok runs at -30min and now -> 30 min gap
        assert gap == 30.0

    def test_l3_multiple_intervals(self):
        """L3 should return max gap across multiple intervals."""
        now = datetime.now(timezone.utc)
        runs = [
            self.make_run((now - timedelta(hours=1, minutes=30)).isoformat().replace('+00:00', 'Z'), 'ok'),
            self.make_run((now - timedelta(hours=1, minutes=10)).isoformat().replace('+00:00', 'Z'), 'ok'),
            self.make_run((now - timedelta(minutes=50)).isoformat().replace('+00:00', 'Z'), 'ok'),
            self.make_run((now - timedelta(minutes=5)).isoformat().replace('+00:00', 'Z'), 'ok'),
        ]
        gap, detail = metrics.compute_gap_max_24h(runs)
        # Sorted: -1h30, -1h10, -50m, -5m
        # Gaps: 20min, 20min, 45min -> max is 45min
        assert gap == 45.0


class TestL4BudgetUtilization:
    """Tests for L4 (budget_utilization) computation on fixture ledger lines."""

    def make_run(self, ts_str: str, elapsed_s: int = 100, smoke: int = 0, **kwargs):
        """Helper to create a run dict."""
        base = {'ts': ts_str, 'elapsed_s': elapsed_s, 'smoke': smoke}
        base.update(kwargs)
        return base

    def test_l4_excludes_smoke_runs(self):
        """L4 should exclude run==smoke==1 runs from utilization calculation."""
        now = datetime.now(timezone.utc)
        runs = [
            self.make_run(now.isoformat().replace('+00:00', 'Z'), elapsed_s=100, smoke=0),  # regular run
            self.make_run((now - timedelta(seconds=30)).isoformat().replace('+00:00', 'Z'), elapsed_s=50, smoke=1),  # smoke=1, excluded
        ]
        result, detail = metrics.compute_budget_utilization(runs)
        # Only 1 non-smoke run with elapsed_s
        assert result['latest'] == round(100/3000, 3)  # 0.033
        assert result['mean'] == round(100/3000, 3)
        assert 'latest' in detail

    def test_l4_computes_mean(self):
        """L4 should compute mean utilization across timer runs."""
        now = datetime.now(timezone.utc)
        runs = [
            self.make_run(now.isoformat().replace('+00:00', 'Z'), elapsed_s=3000, smoke=0),  # util = 1.0
            self.make_run((now - timedelta(seconds=10)).isoformat().replace('+00:00', 'Z'), elapsed_s=1500, smoke=0),  # util = 0.5
        ]
        result, detail = metrics.compute_budget_utilization(runs)
        # Latest is 1.0, mean is (1.0 + 0.5) / 2 = 0.75
        assert result['latest'] == 1.0
        assert result['mean'] == 0.75

    def test_l4_empty_ledger(self):
        """L4 should handle empty ledger gracefully."""
        result, detail = metrics.compute_budget_utilization([])
        assert result == {'latest': 0.0, 'mean': 0.0}
        assert 'no elapsed timer runs' in detail

    def test_l4_single_run(self):
        """L4 should handle single timer run."""
        now = datetime.now(timezone.utc)
        runs = [self.make_run(now.isoformat().replace('+00:00', 'Z'), elapsed_s=3000, smoke=0)]
        result, detail = metrics.compute_budget_utilization(runs)
        assert result['latest'] == 1.0
        assert result['mean'] == 1.0

    def test_l4_with_various_smoke_values(self):
        """L4 should include runs with smoke!=1."""
        now = datetime.now(timezone.utc)
        runs = [
            self.make_run(now.isoformat().replace('+00:00', 'Z'), elapsed_s=9000, smoke=0),  # 3.0 util
            self.make_run((now - timedelta(seconds=1)).isoformat().replace('+00:00', 'Z'), elapsed_s=3000, smoke=2),  # 1.0 util, smoke=2
        ]
        result, detail = metrics.compute_budget_utilization(runs)
        # Both should be included (smoke != 1), sorted by ts desc: 9000s latest
        assert result['latest'] == 3.0  # latest (reverse sorted by ts)
        assert result['mean'] == round((3.0 + 1.0) / 2, 3)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])


class TestRealRegistry:
    """Tests using the actual registry.yaml file."""

    def test_load_actual_registry(self):
        """Should successfully load the actual autonomy/registry.yaml."""
        registry_path = Path(__file__).parent.parent / 'registry.yaml'
        metrics, errors = registry.load_registry(registry_path)

        assert len(errors) == 0, f"Errors loading registry: {errors}"
        assert len(metrics) == 5  # L3, L4, L5 auth_expiry_days, P2s, P3

    def test_actual_registry_has_expected_ids(self):
        """Should find gap_max_24h and budget_utilization in actual registry."""
        registry_path = Path(__file__).parent.parent / 'registry.yaml'
        metrics, errors = registry.load_registry(registry_path)

        ids = [m['id'] for m in metrics]
        assert 'gap_max_24h' in ids
        assert 'auth_expiry_days' in ids
        assert 'budget_utilization' in ids

    def test_actual_registry_has_automated_status_for_l5(self):
        """Should confirm L5 (auth_expiry_days) has 'automated' status."""
        registry_path = Path(__file__).parent.parent / 'registry.yaml'
        metrics, errors = registry.load_registry(registry_path)

        for m in metrics:
            if m['id'] == 'auth_expiry_days':
                assert m['status'] == 'automated'
