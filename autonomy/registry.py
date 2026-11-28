"""Registry loader for metrics definitions."""
import os
import sys
import yaml
from pathlib import Path
from typing import Dict, Any, List, Tuple

ALLOWED_STATUSES = {'automated', 'defined', 'idea'}


def load_registry(registry_path: Path = None) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Load metrics registry from YAML file.
    
    Returns:
        Tuple of (metrics_list, errors_list)
    """
    if registry_path is None:
        registry_path = Path(__file__).parent / "registry.yaml"
    
    errors = []
    metrics = []
    
    if not registry_path.exists():
        errors.append(f"Registry file not found: {registry_path}")
        return metrics, errors
    
    try:
        with open(registry_path) as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        errors.append(f"YAML parsing error: {e}")
        return metrics, errors
    except Exception as e:
        errors.append(f"Error reading registry file: {e}")
        return metrics, errors
    
    if not data or 'metrics' not in data:
        errors.append("Registry must contain 'metrics' key with list")
        return metrics, errors
    
    if not isinstance(data['metrics'], list):
        errors.append("'metrics' must be a list")
        return metrics, errors
    
    seen_ids = set()
    
    for i, entry in enumerate(data['metrics']):
        if not isinstance(entry, dict):
            errors.append(f"Entry {i} must be a dictionary")
            continue
        
        # Validate required fields
        required = ['id', 'question', 'formula', 'source', 'collector', 'target', 'status']
        for field in required:
            if field not in entry:
                errors.append(f"Entry {i} missing required field: {field}")
        
        if 'id' in entry:
            metric_id = entry['id']
            
            # Validate unique ID
            if metric_id in seen_ids:
                errors.append(f"Duplicate metric id: {metric_id}")
            seen_ids.add(metric_id)
            
            # Validate status
            if 'status' in entry and entry['status'] not in ALLOWED_STATUSES:
                errors.append(f"Metric {metric_id} has invalid status: {entry['status']}. "
                            f"Allowed: {ALLOWED_STATUSES}")
        
        metrics.append(entry)
    
    return metrics, errors


def get_metric_by_id(metric_id: str, registry_path: Path = None) -> Dict[str, Any]:
    """Get a specific metric by ID."""
    metrics, _ = load_registry(registry_path)
    for m in metrics:
        if m.get('id') == metric_id:
            return m
    return None


if __name__ == '__main__':
    metrics, errors = load_registry()
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    for m in metrics:
        print(f"{m['id']}: {m['question'][:60]}...")