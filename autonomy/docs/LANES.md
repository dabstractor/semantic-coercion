# LANES — work-tree lanes for parallel work (autonomy/lane.sh)

`autonomy/lane.sh` wraps `git worktree` so every piece of file-writing work happens in its own
lane, never on the main checkout. The main repo is the git repo containing `lane.sh` (resolved with
`git rev-parse --show-toplevel` from the script's realpath); lane work trees live in that toplevel's
parent directory, i.e. `../<id>` relative to the main repo (e.g. `~/projects/sc-lanes/<id>`).

## Usage

```
autonomy/lane.sh new <id>     # work tree at ../<id>, branch lane/<id>, from main repo HEAD
                              # refuses if branch or path already exists
autonomy/lane.sh status       # table of all lane/* branches: work tree path (or "no worktree"),
                              # HEAD, ahead/behind main, dirty?
autonomy/lane.sh gate <id>    # validator gate; exit non-zero with reasons on failure
autonomy/lane.sh merge <id>   # gate, then git merge --no-ff lane/<id> into main
autonomy/lane.sh clean <id>   # remove work tree + delete branch, only if merged into main
```

`gate <id>` checks, over the committed range `main...lane/<id>`:

1. no changed file under `autonomy/revive/` (the kit is gated elsewhere — BRIEF step 7);
2. `bash -n` on every changed `*.sh`;
3. `python3 -m py_compile` on every changed `*.py`;
4. tests, if any test file or any `*.py` under `autonomy/` changed:
   `python3 -m pytest autonomy/tests -q` if pytest is importable, else
   `python3 -m unittest discover -s autonomy/tests` (run in the lane's work tree when present);
5. `git diff --check main...lane/<id>`.

`merge <id>` refuses when: the main checkout is not on `main`, the main checkout is dirty, the gate
fails, or the merge looks like it is running inside an hourly revive run (env `SC_REVIVE_TRIGGER` set,
or the direct parent's `/proc/$PPID/cmdline` contains `sc-revive`). On pass it runs
`git -C <main> merge --no-ff lane/<id> -m "merge(lane/<id>): <subject>"`.

## Rules

- **One writer per lane.** A lane branch is owned by exactly one agent (the lane named in its
  briefId). Nobody else commits to it; the parent integrates. One writer per directory still applies
  inside the lane.
- **Parent-only integration.** Only the parent/orchestrator runs `merge` and `clean` (BACKLOG B7),
  from the main checkout, never from inside a lane and never from an hourly run. The hourly-run
  refusal in `merge` is best effort — it inspects only `SC_REVIVE_TRIGGER` and the direct parent's
  cmdline, so a wrapper chain or a cleared env var can slip past it; the policy (not the check) is
  the real guard.
- **Never edit main while a lane is open** (BRIEF step 4): implementation that writes files goes in
  its own lane.

## How an hourly run uses lanes (BRIEF step 4)

1. Pick the top `open`, not `in-flight` BACKLOG item. If it writes files, `lane.sh new <id>` and do
   the work in `../<id>` on `lane/<id>`; mark the item `in-flight(lane/<id>)` in BACKLOG.
2. Commit in the lane as you go (`git add -A && git commit` inside the work tree).
3. When done, run `lane.sh gate <id>` yourself to fail fast; leave `merge`/`clean` to the parent —
   an hourly run must not integrate lanes (B7: "do NOT merge partial lanes from an hourly run").
4. Record the lane in STATE.md `working_on`/`next` so the next run (or the parent) can
   `status`, `gate`, `merge`, `clean` it.

## Limits

- Gate validates the committed range `main...lane/<id>`; uncommitted changes in a lane work tree are
  not gated (commit first — BRIEF step 9 requires a commit anyway).
- `clean` force-removes a dirty work tree only after confirming the branch is merged into main;
  uncommitted changes in it are lost (warned on stderr).
- `new` branches from the main repo's current HEAD, whatever branch that is; `merge` additionally
  requires the main checkout to be on `main` and clean.
- Tests run in the lane work tree when it exists, otherwise in the main repo.
