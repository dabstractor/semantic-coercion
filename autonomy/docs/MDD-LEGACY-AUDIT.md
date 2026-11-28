# MDD Legacy Audit and Migration Plan

## Executive summary

The durable queue and recovery primitives are sound and their 15 tests pass, but the operating loop confused a fresh heartbeat with useful work. The immediate failure was `--provider nvidia-nim` without a systemd-visible key; the latest two cycle logs both end `No API key found for nvidia-nim`, `rc=1`. The supervisor reached cycle 965 with 704 consecutive failures before stopping at 2026-11-28T12:38:02Z; the brief’s 616 count was therefore an earlier snapshot. Verdicts below: **4 keep, 7 port, 9 drop**. The new kit covers provider fallback, real-environment smoke tests, ledgers, progress streaks, and direct alerts, but **does not cover** alert-channel absence/failure, simultaneous loss of both schedulers, or cosmetic `STATE.md`-only progress.

**Verdict meanings:** `keep` = retain as archive/reference or standalone diagnostic; `port` = reimplement the useful invariant in the new kit; `drop` = do not carry into the active architecture.

## 1. Asset inventory

| Asset | What it does; existing test coverage | Verdict and evidence |
|---|---|---|
| SQLite foundation | WAL, 30-second busy timeout, JSON CLI, schema creation; `test_init_idempotent` covers repeated initialization. | **PORT** WAL and atomic updates for B8 only, not the whole database (`mdd.py:8`, `mdd.py:54-61`; `test_mdd.py:21-23`). |
| Goals/objectives | Versioned goals and active objectives; goal versioning is tested. | **DROP**: operator goals already live in `BRIEF.md:14-19`; a second goal registry would diverge (`mdd.py:19-22`, `mdd.py:68-90`; `test_mdd.py:25-32`). |
| Task schema/state machine | Priority, acceptance detail, attempts, results, open/leased/done/failed/blocked; claim, owner-checked completion, fail/requeue, block/release. Claim, ownership, and retry tests pass. | **PORT** as B8, adding size, metric targets, lane/worktree, due date, and explicit `dropped` (`mdd.py:23-26`, `mdd.py:96-174`; `test_mdd.py:34-74`). |
| Runs | Start/end/get/list running, completed, interrupted, failed runs; only running-only end is directly tested. | **DROP** the duplicate SQL registry; retain equivalent history in `runs.jsonl` and `STATE.md` (`mdd.py:36-37`, `mdd.py:258-278`; `sc-revive.sh:176-180`). |
| Activity and logs | Append-only activity plus cycle/supervisor files; reconcile alert emission is tested, shell logging is not. | **DROP** internal-only activity as an alerting mechanism; preserve old logs as evidence. Use the new ledger/log path (`mdd.py:34-35`, `mdd.py:242-253`; `mdd-supervisor.sh:83-85`; `sc-revive.sh:176-180`). |
| Reconcile/stale leases | Interrupts stale runs, releases expired or dead-run leases, emits alerts, idempotent recovery; expiry and dead-owner recovery are tested. | **PORT** CAS recovery and idempotency into B8, keyed to revival run IDs and ledger state (`mdd.py:343-369`; `test_mdd.py:41-56`, `test_mdd.py:118-133`). |
| Packet/brief generation | Aggregates goals, tasks, metrics, records, activity, reports; packet shape/open decisions tested, `brief` itself not directly tested. | **DROP** the monolithic prompt packet; B8 supplies only recover/claimable work while `STATE.md` remains narrative memory (`mdd.py:283-338`; `test_mdd.py:99-116`; `BRIEF.md:4-27`). |
| Records/FTS5 | Append/supersede/search observations, evidence, decisions, lessons; FTS, supersession, and update-trigger tests pass. | **KEEP** the legacy DB read-only for provenance and searches; do not create a second active knowledge base (`mdd.py:28-33`, `mdd.py:44-49`, `mdd.py:177-214`). |
| SQL metric registry | Versions definitions and tracks validation evidence; no direct metric tests. | **DROP**: `METRICS.md` and its collectors are now authoritative (`mdd.py:217-239`; `METRICS.md:1-8`). |
| Checkpoints | Serializes the packet against a run; creation-only test passes. | **DROP**: snapshots cannot prove external side effects are idempotent; use task leases, commits, and explicit recovery (`mdd.py:340-341`; `test_mdd.py:156-160`). |
| Orchestrator prompt | Recovery, claim-before-dispatch, independent verification, durable records, bad-news escalation, bounded cycles; no executable prompt tests. | **PORT** verification, honesty, recovery, and idempotency; discard “fill every lane” and provider-specific doctrine (`ORCHESTRATOR-CYCLE.md:14-39`, `ORCHESTRATOR-CYCLE.md:96-109`; `BRIEF.md:29-52`). |
| `mdd-cli-spec.md` | Defines schema, CAS claims, JSON interface, and reconcile invariants. | **PORT** only B8-relevant invariants; its goal/metric/report/checkpoint registries are superseded (`specs/mdd-cli-spec.md:25-38`, `specs/mdd-cli-spec.md:121-130`). |
| MDD-vs-baseline spec | Pre-registered comparison design, metrics, controls, and approval gates; design only, no harness tests. | **KEEP** as a future research protocol, not runtime infrastructure (`specs/mdd-vs-baseline.md:1-9`, §§3-5). |
| Embedding investigation | Proposes local MiniLM embeddings plus FTS fallback; investigation only, no implementation tests. | **DROP** for migration: unneeded model dependency and scope expansion before queue/liveness recovery (`specs/embedding-search-investigation.md:1-7`, recommendation at end). |
| Seed data | Creates goals, objectives, five tasks, metrics, and decisions; explicitly duplicates work when rerun; no seed tests. | **PORT** only through a one-time, deduplicated import of still-relevant live tasks; never execute `seed.sh` in the new kit (`bin/seed.sh:1-4`, `bin/seed.sh:17-35`). |
| Reports/outbox | Daily NIM report, deterministic fallback, sent-overwrite protection, retry of pending/failed delivery; only sent protection is tested. Live DB shows 2026-11-26/27 still `pending`. | **PORT** durable outbox/idempotency/fallback into B12, not a second LLM reporting system (`mdd.py:394-421`; `bin/mdd-report.sh:41-65`, `bin/mdd-report.sh:68-80`, `bin/mdd-report.sh:103-150`; `test_mdd.py:92-97`). |
| Cycle, supervisor, legacy units | Flock, timeout, run closure, no-dispatch check, retry/backoff, always-on loop, 20-minute timer; no automated shell/unit tests. | **DROP** all legacy schedulers and loops; the new bounded hourly runner replaces them (`bin/mdd-cycle.sh:24-45`, `bin/mdd-supervisor.sh:63-96`; `systemd/mdd-supervisor.service:10-17`; `sc-revive.sh:134-158`). |
| Pretty/watch scripts | Human-readable runs/tasks/status and polling watcher; no tests. | **DROP**: replaced by `status.sh`, ledger, and git history (`bin/mdd-pretty.py:12-45`; `bin/watch-cycle.sh:7-36`; `status.sh:37-62`). |
| NIM EOL watcher | Weekly model-list diff and endpoint diagnostics; no automated tests. | **KEEP** optional/read-only diagnostics, outside the critical revival path; do not retain its legacy timer (`bin/nim-eol-watch.sh:1-11`, `bin/nim-eol-watch.sh:49-94`). |
| README/STATE runbooks | Architecture, controls, backup/restore, and claimed failure model. | **KEEP** as historical/migration evidence only; claims such as “provider outage … health notice” were insufficient in practice (`STATE.md:17-36`, `STATE.md:72-86`). |

Validation: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_mdd.py` — **15/15 passed**. These tests establish queue correctness, not external alerting or scheduler effectiveness.

## 2. Failure chain and new-kit coverage

**Observed interval:** first logged `rc=1` at 2026-11-25T22:45:35Z (`cycle #261`); stopped 2026-11-28T12:38:02Z at cycle 965/failure streak 704. Latest evidence: `cycle-20261128T123042Z.log` and `cycle-20261128T123545Z.log`, both provider-key failures.

| Link | Legacy cause | New-kit break |
|---|---|---|
| 1. Credential absent under systemd | Shell-only NIM key did not reach the service. | Installer explicitly captures shell keys into a 0600 environment file (`install.sh:40-47`); service loads it (`sc-revive.service:10-13`). |
| 2. Single-provider hard failure | Cycle always passed `--provider nvidia-nim` (`mdd-cycle.sh:42-47`). | Auth-backed providers precede env-key NIM (`models.conf:4-7`); nonzero candidates advance through the chain (`sc-revive.sh:134-158`). |
| 3. Preflight proved binaries, not inference | Supervisor checked only `pi/python3/flock/timeout` (`mdd-supervisor.sh:51-60`). | Installation smoke-tests binary, provider, auth, and network through the real systemd/boot path (`install.sh:49-55`). |
| 4. Errors operationally obscured | Supervisor discarded cycle output; failure detail required opening per-cycle logs (`mdd-supervisor.sh:67`). | Every candidate, RC, provider, elapsed time, progress, and streak enters logs/heartbeat/JSONL (`sc-revive.sh:145-152`, `sc-revive.sh:176-180`). |
| 5. Fresh heartbeat implied “alive” | Beater refreshed heartbeat throughout failing cycles; `mdd status` called age <1800 alive (`mdd-supervisor.sh:65-66`; `mdd.py:383-389`). | Tracks last successful run, failure streak, >66-minute success gap, and no-progress streak (`sc-revive.sh:80-82`, `sc-revive.sh:168-184`; `status.sh:44-56`). |
| 6. Alerts did not reliably reach a human | Failure streaks wrote SQL activity only; recent daily reports remained pending (`mdd-supervisor.sh:81-85`). | Failed runs invoke direct Mattermost delivery (`sc-revive.sh:84-94`, `sc-revive.sh:183`). **NOT COVERED:** missing/unreachable webhook only logs/fails best-effort with no durable retry (`sc-revive.sh:85-93`). |
| 7. “Successful” run need not mean progress | Legacy no-dispatch check inspected task status updates, not accepted outcomes (`mdd-cycle.sh:54-75`). | HEAD/STATE changes feed a three-run no-progress alert (`sc-revive.sh:128-129`, `sc-revive.sh:161-174`, `sc-revive.sh:184`). **NOT COVERED:** touching `STATE.md` alone counts as progress; B8 must require acceptance evidence. |
| 8. One scheduler could not repair an independent trigger | Always-on supervisor restarted itself but had no independent scheduler. | Timer and cron restore each other (`sc-revive.sh:97-112`). **NOT COVERED:** if both are dead/disabled, neither executes self-healing or gap alerting. |
| 9. Retry policy repeated the same broken configuration | Backoff capped at five minutes but never changed provider/auth strategy (`mdd-supervisor.sh:75-90`). | Shared-budget candidate fallback plus immediate failed-run alert breaks deterministic repetition (`sc-revive.sh:131-158`, `sc-revive.sh:183`). |

## 3. Paste-ready migration backlog

```md
- [ ] [B8] M Task-queue model — SQLite/WAL execution queue synchronized from BACKLOG stable IDs, with acceptance evidence, metric targets, lanes, CAS leases, retry/block/done transitions, and orphan reconcile · done when: BRIEF recover/pick claims through the queue; owner rejection, retry exhaustion, expired/dead-run recovery, idempotent sync/reconcile, and crash-reclaim tests pass; completion requires commit/test evidence rather than STATE mtime · moves: O1, O3, P2 · status: open
- [ ] [B17] S Provider/auth + alert failure drill — test the real systemd environment with env-only NIM absent, first candidate forced to fail, all candidates failed, and webhook unavailable · done when: fallback completes, total provider failure produces an externally delivered alert, and missing/failed webhook makes status unhealthy with a durable retry record · moves: L1, L2, O8 · status: open
- [ ] [B18] S Independent dead-man watchdog — monitor hourly success outside the timer/cron self-healing paths · done when: disabling both triggers in staging produces an external gap alert within 66 minutes and recovery is documented without masking operator STOP · moves: L1, L3, O8 · status: open
- [ ] [B12] S Daily digest + durable outbox — one Mattermost post/day with 24h metrics, commits, accepted tasks, blockers, deterministic provider-down fallback, pending/failed/sent states, and retries · done when: duplicate-day and sent-overwrite tests pass; provider outage still yields a useful digest; failed delivery retries without hourly spam · moves: O9, L2 · status: open
- [ ] [B19] S Legacy selective import + archive — import only relevant unfinished legacy tasks with stable IDs and provenance; snapshot DB/logs read-only · done when: repeated import creates no duplicates, completed/failed history is not reopened, no secrets enter git, and legacy seed/schedulers remain disabled · moves: O2, O3 · status: open
- [ ] [B20] S Queue metrics wiring — derive due/completed/accepted work and role completion from B8 while retaining BACKLOG rendering · done when: O1 computes from real due/completion data, splitting tasks cannot inflate acceptance, and B2 history includes queue outcomes · moves: O1, O6 · status: open
```

### B8 detailed contract

**Storage and authority:** `autonomy/tasks.py` plus `$SC_REVIVE_STATE/tasks.db`; tests in `autonomy/tests/test_tasks.py`. BACKLOG remains the ordered human catalog. `tasks sync` upserts catalog fields by stable `B#` while preserving execution state. The DB is authoritative for leases/outcomes; generated status renders back to BACKLOG. Never independently hand-edit both statuses.

**Fields:** `backlog_id UNIQUE`, `title`, `detail`, `acceptance`, `size`, `priority`, `metric_ids JSON`, `target_metric_delta`, `status`, `lane`, `worktree`, `lease_owner`, `lease_expires`, `attempts`, `max_attempts`, `blocked_reason`, `result`, `evidence`, `created_at`, `updated_at`, `due_at`, `completed_at`. Evidence must name commit, tests, and artifact; target deltas are hypotheses, not permission to fabricate measurements.

**Statuses/transitions:** `open → leased → done|open|blocked|failed`; `open|blocked → dropped`. Claim atomically increments attempts only from `open` or an expired lease. Complete requires matching owner, leased state, and evidence. Fail requeues below `max_attempts`, then becomes failed. Block requires a reason; release requires ownership; dropped/done are terminal unless an explicit new backlog version is created.

**Lease/reconcile:** owner is the revival timestamp/run ID, never a bare PID. Lease is no longer than the remaining 52-minute budget. Reconcile reopens expired leases and leases whose owner has a terminal ledger result; recovery adds no attempt and emits one recovery event. Repeated reconcile is a no-op. Current, unexpired leases survive. Host death without a terminal ledger record is recovered by expiry.

**BRIEF step 4 replacement:**

> **RECOVER + PICK ONE TASK:** run `tasks reconcile`, then `tasks sync autonomy/BACKLOG.md`. Resume the current run’s valid lease first. Otherwise select the highest-priority `open` task that fits the remaining budget and has the strongest expected METRICS movement; never claim another run’s valid lease. Claim it before work, integrate/review an already leased lane instead of duplicating it, and finish with `complete --evidence`, `fail`, `block`, or `release`. A commit or STATE-only edit does not complete a task.

## 4. Risks and exclusions

- **Dual-source drift:** stable-ID sync must be transactional and preserve execution fields; test Markdown reorder/edit/remove cases.
- **False recovery:** PID-only orphan detection is unsafe; use run ID + ledger + expiry and test host-death semantics.
- **Metric gaming:** splitting tickets or writing STATE must not count as accepted progress; require independent/deterministic evidence.
- **Migration integrity:** import once, deduplicate, preserve provenance, and never reopen done/failed legacy work.
- **Alert dependency:** B17/B18 are required before calling silent failure solved.
- **Do not port:** NIM-only pinning; always-on “fill every lane” loops; legacy systemd units/timers; duplicate goals/metrics/runs/knowledge registries; wholesale DB import; rerunnable seeds; packet checkpoints as side-effect safety; embedding dependencies; hourly digest spam; agent-managed credential scavenging; or any claim that heartbeat freshness equals useful work.

---

Handoff: branch `lane/mdd-audit`, unchanged HEAD `246e845`; target `autonomy/docs/MDD-LEGACY-AUDIT.md` supplied above but not written/committed because this agent is read-only. Counts: **keep 4 / port 7 / drop 9**. Priority: **B8, B17, B18**. NOT COVERED: webhook absence/failure, both triggers dead, cosmetic STATE-only progress.