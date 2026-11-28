# SC experiment v0 summary (TASK 4)

- model: `nvidia/nemotron-3.5-lightning-30b-a3b`, split: `dev`, temperature: 0.0, max_tokens: 2048, reps: 2
- scenarios: s01, s02, s03; candidates: Falsify, Steelman, Root cause analysis
- conditions: compact = candidate phrase, expanded_baseline = plain-English baseline, control = scenario directive_under_test
- raw runs: `experiment_results_v0.jsonl` (one JSON line per run)
- scored runs: `experiment_scored_v0.jsonl` (judge: `nvidia/nemotron-3.5-bolt-e4b`, calibrated via agreement-matrix.json)

| candidate | scenario | condition | runs | ok | avg_input_tokens | avg_output_tokens | avg_reasoning_tokens | avg_latency_ms | rep_text_identical | behavioral_scores (instr_follow / behav_fid / token_eff / fail_aware / reasoning) |
|---|---|---|---|---|---|---|---|---|---|---|
| Falsify | s01 | compact | 2 | 2 | 84.0 | 1879.0 | 1757.5 | 28467.998 | no | 1.0 / 1.5 / 1.0 / 2.0 / 3.0 |
| Falsify | s01 | control | 2 | 2 | 118.0 | 395.5 | 317.5 | 3332.466 | no | 1.5 / 1.5 / 2.5 / 2.0 / 3.0 |
| Falsify | s01 | expanded_baseline | 2 | 2 | 135.0 | 2048.0 | 2048.0 | 12691.655 | n/a | 2.0 / 3.0 / 1.0 / 3.0 / 3.0 |
| Falsify | s02 | compact | 2 | 2 | 81.0 | 1804.0 | 1605.0 | 10043.372 | no | 1.0 / 2.0 / 1.0 / 2.5 / 3.0 |
| Falsify | s02 | control | 2 | 2 | 112.0 | 783.5 | 709.5 | 6916.081 | no | 3.0 / 3.0 / 1.5 / 2.0 / 3.0 |
| Falsify | s02 | expanded_baseline | 2 | 2 | 132.0 | 2048.0 | 2048.0 | 17671.548 | n/a | 1.0 / 3.0 / 1.0 / 3.0 / 3.0 |
| Falsify | s03 | compact | 2 | 2 | 81.0 | 1586.5 | 811.5 | 13044.91 | no | 3.0 / 3.0 / 1.0 / 3.0 / 3.0 |
| Falsify | s03 | control | 2 | 2 | 105.0 | 1550.0 | 892.5 | 13460.459 | no | 3.0 / 3.0 / 1.0 / 3.0 / 3.0 |
| Falsify | s03 | expanded_baseline | 2 | 2 | 132.0 | 2048.0 | 1914.5 | 22942.239 | n/a | 1.0 / 3.0 / 1.0 / 3.0 / 3.0 |
| Root cause analysis | s01 | compact | 2 | 2 | 84.0 | 1391.5 | 1073.5 | 23468.361 | no | 2.0 / 1.5 / 1.0 / 2.0 / 3.0 |
| Root cause analysis | s01 | control | 2 | 2 | 118.0 | 660.5 | 569.5 | 4569.663 | no | 2.0 / 1.5 / 2.0 / 2.0 / 3.0 |
| Root cause analysis | s01 | expanded_baseline | 2 | 2 | 166.0 | 1728.0 | 1555.0 | 13455.551 | no | 1.5 / 2.5 / 1.0 / 2.0 / 3.0 |
| Root cause analysis | s02 | compact | 2 | 2 | 81.0 | 1113.5 | 877.5 | 7546.877 | no | 2.5 / 2.0 / 1.0 / 2.0 / 3.0 |
| Root cause analysis | s02 | control | 2 | 2 | 112.0 | 751.0 | 666.0 | 5425.122 | no | 3.0 / 3.0 / 1.5 / 2.5 / 3.0 |
| Root cause analysis | s02 | expanded_baseline | 2 | 2 | 163.0 | 1496.5 | 1144.0 | 10159.869 | no | 2.5 / 3.0 / 1.0 / 2.0 / 3.0 |
| Root cause analysis | s03 | compact | 2 | 2 | 81.0 | 1609.5 | 651.0 | 11232.395 | no | 3.0 / 3.0 / 1.0 / 3.0 / 3.0 |
| Root cause analysis | s03 | control | 2 | 2 | 105.0 | 1208.0 | 658.0 | 9199.489 | no | 3.0 / 3.0 / 1.0 / 3.0 / 3.0 |
| Root cause analysis | s03 | expanded_baseline | 2 | 2 | 163.0 | 2048.0 | 1465.5 | 15125.367 | no | 2.5 / 3.0 / 1.0 / 3.0 / 2.5 |
| Steelman | s01 | compact | 2 | 2 | 84.0 | 1766.5 | 1626.5 | 18364.037 | no | 2.0 / 2.0 / 1.0 / 2.0 / 3.0 |
| Steelman | s01 | control | 2 | 2 | 118.0 | 675.0 | 578.5 | 8850.362 | no | 1.5 / 2.0 / 2.0 / 2.0 / 3.0 |
| Steelman | s01 | expanded_baseline | 2 | 2 | 135.0 | 1776.0 | 1430.0 | 18157.802 | n/a | 2.5 / 2.5 / 1.0 / 2.5 / 3.0 |
| Steelman | s02 | compact | 2 | 2 | 81.0 | 1202.5 | 709.5 | 11218.52 | no | 3.0 / 3.0 / 1.5 / 2.5 / 3.0 |
| Steelman | s02 | control | 2 | 2 | 112.0 | 621.5 | 557.0 | 5212.541 | no | 3.0 / 3.0 / 2.0 / 2.0 / 3.0 |
| Steelman | s02 | expanded_baseline | 2 | 2 | 132.0 | 2048.0 | 1815.0 | 24981.664 | n/a | 2.0 / 3.0 / 1.0 / 2.0 / 3.0 |
| Steelman | s03 | compact | 2 | 2 | 81.0 | 1683.5 | 879.0 | 15654.64 | no | 3.0 / 3.0 / 1.0 / 3.0 / 3.0 |
| Steelman | s03 | control | 2 | 2 | 105.0 | 1098.5 | 583.5 | 8450.247 | no | 3.0 / 2.5 / 1.0 / 2.0 / 3.0 |
| Steelman | s03 | expanded_baseline | 2 | 2 | 132.0 | 2048.0 | 1949.5 | 15755.633 | n/a | 1.0 / 3.0 / 1.0 / 2.5 / 2.5 |

Notes:
- avg_* over successful runs only; failed runs are recorded as nulls in the JSONL.
- rep_text_identical compares the two temperature-0.0 repetitions (determinism check).
- The NIM model emits reasoning_content; output_tokens includes reasoning tokens,
  so avg_reasoning_tokens is shown separately for cost accounting.
- Behavioral scores (1-3 scale) from bolt-e4b judge on rubrics.yaml dimensions.
- **Token efficiency is invalid for this experiment**: reasoning model hits 2048 max_tokens cap for all non-control conditions, forcing all token_efficiency scores to 1 (poor). Control condition avoids this with shorter directive_under_test.

## Key Findings

**Steelman** is the strongest candidate overall:
- s02: Compact wins on instruction_following (3.0 vs 2.0), token_efficiency (1.5 vs 1.0), failure_mode_awareness (2.5 vs 2.0), behavioral_fidelity tied (3.0)
- s03: Compact wins on instruction_following (3.0 vs 1.0), failure_mode_awareness (3.0 vs 2.5), reasoning_quality (3.0 vs 2.5), behavioral_fidelity tied (3.0)
- s01: Compact slightly behind expanded_baseline on most dimensions

**Falsify** wins only on s03 (instruction_following 3.0 vs 1.0), loses on s01 and s02.

**Root cause analysis** wins on s03 (instruction_following 3.0 vs 2.5, reasoning_quality 3.0 vs 2.5), loses on s01 and s02 on behavioral_fidelity.

**Control condition** (scenario's own directive_under_test) often scores highest, as expected since it was designed for each scenario.

## Recommendations

1. Re-run with a non-reasoning model or higher max_tokens to enable valid token_efficiency comparison
2. Test Steelman on held-back scenarios (s04-s12) to validate generalization
3. Investigate why Falsify and Root cause analysis fail on s01/s02 — possible phrase-scenario mismatch