# METRICS — success-metrics registry for the autonomy system (v0, seeded 2026-11-28)

Rule: nothing is built before the metric it moves is named here; nothing is "done" until that metric is
measured from real data. Columns: id · question · formula · source · collector · target · status.
Status: `automated` (metrics.py computes it) · `defined` (collector pending) · `idea` (needs definition).
Processes a metric can cover: liveness · intake · research · planning · implementation · review · validation ·
metrics-collection · packaging · comms.

## Liveness (is the system alive and working every hour?)
| id | question | formula | source | collector | target | status |
|---|---|---|---|---|---|---|
| L1 revival_coverage_24h | of the hours that had an opportunity, how many had a successful run? | ok runs / hours with ≥1 attempt (24h) | runs.jsonl | metrics.py | ≥ 0.95 | automated |
| L2 revival_fail_streak | how many runs in a row failed? | consecutive failed runs | heartbeat | metrics.py | 0 | automated |
| L3 gap_max_24h | longest stretch with no successful run | max(ts_ok[i+1] − ts_ok[i]) | runs.jsonl | metrics.py | ≤ 66 min while machine is on | automated |
| L4 budget_utilization | was the hour's budget used productively? | elapsed / budget (per run), plus whether the run ended because the backlog ran dry | runs.jsonl + STATE | metrics.py | 0.3–0.9; never "exited early, idle" | automated |
| L6 ledger_finalization_rate | do hourly runs externalize a terminal handoff before the wrapper kills them? | hourly run IDs with an `ended` line / hourly run IDs with a `began` line | STATE.md run log | one-off parser measured 3/5=0.60 at 2026-11-28T21:42Z; automate next | 1.0 | idea |

## Progress (does work land?)
| id | question | formula | source | collector | target | status |
|---|---|---|---|---|---|---|
| P1 hours_since_progress | how long since the last real change? | hours since last `revive(` commit | git log | metrics.py | ≤ 2 | automated |
| P2 runs_with_progress_ratio_7d | what share of runs change the repo? | runs with progress / runs (7d) | runs.jsonl | metrics.py | ≥ 0.9 | automated |
| P3 commit_size_discipline | are changes reviewable? | median files changed per `revive(` commit; % commits > 400 lines | git log | metrics.py | median ≤ 6 files; < 20% large | defined |

## Outcome (is the operator's goal actually being achieved?)
| id | question | formula | source | collector | target | status |
|---|---|---|---|---|---|---|
| O1 objective_completion_rate | are backlog items closing on schedule? | items done / items due per week | BACKLOG.md | backlog parser | ≥ 0.8 | defined |
| O2 time_to_first_commit_on_goal | how fast does a new goal turn into code? | hours from goal entering BACKLOG to first committed implementation | BACKLOG + git log | collector | ≤ 1 h | defined |
| O3 rework_rate | how much landed work gets undone? | commits reverted or "fixed" within 48h / commits | git log | collector | ≤ 0.15 | defined |
| O4 review_true_positive_rate | when a reviewer speaks, is it right? | confirmed findings / findings raised | review artifacts + triage notes | collector | ≥ 0.6 | defined |
| O5 findings_closure_time | how fast do confirmed findings get fixed? | median runs from confirmed → fixed | STATE/BACKLOG | collector | ≤ 3 runs | defined |
| O6 metric_coverage | is every process measured? | processes with a metric AND an automated collector / processes | this file | collector | 1.0 | defined |
| O7 research_yield | does research produce implementable threads? | research-born items implemented / research-born items | BACKLOG | collector | ≥ 0.3 | defined |
| O8 unattended_days | how long without needing a human correction? | consecutive days with 0 operator redirections | STATE blockers / run log | collector | growing | defined |
| O9 human_corrections_per_day | how often does the operator have to steer? | operator messages that redirect work / day | run log (manual entry) | collector | → 0 | defined |
| O10 cost_per_commit | what does a landed change cost? | provider requests (and tokens where logged) per `revive(` commit | session files | collector | trend down | idea |
| O11 gated_to_merge_latency | how long does validated work wait to land? | median first-main-merge timestamp − first gate-pass timestamp per lane | BACKLOG gate evidence + git log | collector pending; start with B8/B40 timestamps | ≤ 1 run | defined |
| O12 validated_lane_merge_queue | how much validated work is still blocked from main? | count unique clean gate-PASS lanes with no main merge | BACKLOG gate evidence + `lane.sh status` + git ancestry | one-off audit: 9 lanes at 2026-11-28T23:31Z; automate from lane metadata next | 0 | defined |
| O13 orchestrator_conflict_resolution | do concurrent runs retain one low-context orchestrator without losing work? | conflicts with explicit ownership notice + peer handoff + preserved lanes / conflicts detected | STATE run log + native/mesh envelopes + lane status | manual audit measured 1/1=1.0 for 20261128T190000; automate structured conflict/handoff events (B44) | 1.0 | defined |

## Daily self-improvement ritual (B47; repository-scoped native team only)
| id | question | formula | source | collector | target | status |
|---|---|---|---|---|---|---|
| I1 morning_decision_latency | does strategy selection consume the day? | minutes 09:00 local → frozen experiment card | daily experiment card | improvement collector pending | median ≤30 min; absolute ≤180 | defined |
| I2 ritual_overhead_ratio | does the ritual displace bulk work? | council orchestrator minutes / productive run minutes | session + runs + daily card | improvement collector pending | ≤0.15 and no ritual-caused roadmap gate miss | defined |
| I3 daily_experiment_closure | do experiments produce honest decisions? | days with independent promote/reject/inconclusive / days started | daily cards + raw artifacts | improvement collector pending | ≥0.80; every closure links artifacts | defined |
| I4 improvement_net_success | do improvements retain value? | primary gains surviving 72h without counter-regression / completed experiments | post-merge collectors + canary | improvement collector pending | baseline after 5; never promote activity alone | defined |
| I5 improvement_rework_rate | does self-improvement create churn? | promoted changes rolled back/repaired within 72h / promoted changes | git log + canary cards | improvement collector pending | ≤0.15; publish every rollback | defined |
| I6 research_cost_per_accepted_artifact | does research produce evidence without credit blowouts? | reported total session tokens / independently accepted artifacts, with requests and zero-artifact runs beside it | session files + review + experiment card | B24 parser + B51 aggregate circuit breaker | trend down; stop at aggregate cap and investigate every zero-artifact run | defined |

## Per-role quality gates (swarm members; evidence from validator runs and review triage)
| id | question | formula | target | status |
|---|---|---|---|---|
| R-task_<role> | does this role finish what it is given? | tasks completed to acceptance / tasks assigned | ≥ 0.85 | idea |
| R-review_<role> | is this reviewer's output worth reading? | its true-positive rate (O4 per role) | ≥ 0.6 | idea |
| R-cost_<role> | requests per completed task | requests / tasks | trend down | idea |

## History
Every run appends a snapshot `{ts, metric_id: value}` to `~/.local/share/sc-revive/metrics_history.jsonl`;
trends (Δ24h, Δ7d) are shown by `status.sh`. Owner of this file: the metrics framework (BACKLOG B2).
