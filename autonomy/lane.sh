#!/usr/bin/env bash
# lane.sh — git-worktree lane helper (BACKLOG B3).
#
# Commands:
#   new <id>    create work tree ../<id> on branch lane/<id> from the main repo's HEAD
#   status      table of all lane/* branches
#   gate <id>   validator gate; exit non-zero with reasons on failure
#   merge <id>  gate, then merge --no-ff into main (refuses inside an hourly run / dirty main)
#   clean <id>  remove work tree + delete branch, only if merged into main
#
# The "main repo" is the git repo containing this script, resolved with
# `git rev-parse --show-toplevel` from the script's realpath; lane work trees live
# in that toplevel's parent directory (../<id> relative to the main repo).
#
# Dependencies: git, bash, python3 only.
set -euo pipefail

MAIN_BRANCH="${SC_LANE_MAIN_BRANCH:-main}"

self_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
MAIN="$(git -C "$self_dir" rev-parse --show-toplevel)"
LANES_ROOT="$(dirname "$MAIN")/sc-lanes"; mkdir -p "$LANES_ROOT" 2>/dev/null   # one convention: <parent-of-repo>/sc-lanes/<id>

err() { printf 'lane.sh: error: %s\n' "$*" >&2; }
die() { err "$@"; exit 1; }

valid_id() { [[ "$1" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; }

lane_ref() { printf 'lane/%s' "$1"; }

cmd_new() {
    local id="${1:-}" path ref
    [[ -n "$id" ]] || die "usage: lane.sh new <id>"
    valid_id "$id" || die "invalid id '$id' (allowed: [A-Za-z0-9._-], must start alnum)"
    ref="$(lane_ref "$id")"
    path="$LANES_ROOT/$id"
    git -C "$MAIN" show-ref --verify --quiet "refs/heads/$ref" \
        && die "branch $ref already exists"
    [[ ! -e "$path" ]] || die "path $path already exists"
    git -C "$MAIN" worktree add "$path" -b "$ref"
    printf 'created lane %s\n  worktree: %s\n  branch:   %s (from %s HEAD)\n' \
        "$id" "$path" "$ref" "$MAIN"
}

cmd_status() {
    local branches wt branch head behind ahead dirty line
    # map branch -> worktree path
    local -A wt_of=()
    local cur_wt='' cur_br=''
    while IFS= read -r line; do
        case "$line" in
            worktree\ *) cur_wt="${line#worktree }" ;;
            branch\ *)   cur_br="${line#branch refs/heads/}"
                         [[ "$cur_br" == lane/* ]] && wt_of["$cur_br"]="$cur_wt" ;;
        esac
    done < <(git -C "$MAIN" worktree list --porcelain)
    branches="$(git -C "$MAIN" for-each-ref --format='%(refname:short)' 'refs/heads/lane/*')"
    printf '%-24s %-40s %-10s %-12s %s\n' LANE WORKTREE HEAD AHEAD/BEHIND DIRTY
    if [[ -z "$branches" ]]; then
        printf '%s\n' '(no lane/* branches)'
        return 0
    fi
    while IFS= read -r branch; do
        [[ -n "$branch" ]] || continue
        wt="${wt_of[$branch]:-}"
        head="$(git -C "$MAIN" rev-parse --short "$branch")"
        # rev-list --left-right --count main...lane: "<in main only> <in lane only>"
        read -r behind ahead <<<"$(git -C "$MAIN" rev-list --left-right --count "$MAIN_BRANCH...$branch")"
        if [[ -n "$wt" && -d "$wt" ]]; then
            if [[ -n "$(git -C "$wt" status --porcelain)" ]]; then dirty=yes; else dirty=no; fi
        else
            wt='(no worktree)'; dirty='-'
        fi
        printf '%-24s %-40s %-10s %-12s %s\n' "$branch" "$wt" "$head" "$ahead/$behind" "$dirty"
    done <<<"$branches"
}

# changed files introduced by the lane (committed, relative to merge-base with main)
lane_changed_files() { git -C "$MAIN" diff --name-only "$MAIN_BRANCH...$(lane_ref "$1")"; }

# Validate one changed file straight from the lane ref (the file may not exist on
# disk in the main checkout). check_sh / check_py print ok/FAIL and return rc.
check_sh() {
    local ref="$1" f="$2" t
    git -C "$MAIN" cat-file -e "$ref:$f" 2>/dev/null || return 0   # deleted in lane
    t="$(mktemp "${TMPDIR:-/tmp}/lane-gate-sh.XXXXXX")"
    git -C "$MAIN" show "$ref:$f" >"$t"
    if bash -n "$t" 2>"$t.err"; then
        printf 'gate ok: bash -n %s\n' "$f"
    else
        printf 'GATE FAIL: bash -n %s\n%s\n' "$f" "$(cat "$t.err")"
        rm -f "$t" "$t.err"; return 1
    fi
    rm -f "$t" "$t.err"; return 0
}

check_py() {
    local ref="$1" f="$2" t
    git -C "$MAIN" cat-file -e "$ref:$f" 2>/dev/null || return 0
    t="$(mktemp "${TMPDIR:-/tmp}/lane-gate-py.XXXXXX")"
    git -C "$MAIN" show "$ref:$f" >"$t"
    if python3 -m py_compile "$t" 2>"$t.err"; then
        printf 'gate ok: py_compile %s\n' "$f"
    else
        printf 'GATE FAIL: py_compile %s\n%s\n' "$f" "$(cat "$t.err")"
        rm -f "$t" "$t.err"; return 1
    fi
    rm -f "$t" "$t.err"; return 0
}

cmd_gate() {
    local id="${1:-}" ref files f rc=0 ran_tests=0
    [[ -n "$id" ]] || die "usage: lane.sh gate <id>"
    ref="$(lane_ref "$id")"
    git -C "$MAIN" show-ref --verify --quiet "refs/heads/$ref" \
        || die "no branch $ref"
    files="$(lane_changed_files "$id")"
    export PYTHONPYCACHEPREFIX="${TMPDIR:-/tmp}/lane-gate-pycache.$$"

    # 0. kit dir autonomy/revive/ is gated elsewhere — forbid lane changes there
    while IFS= read -r f; do
        [[ -n "$f" ]] || continue
        if [[ "$f" == autonomy/revive/* ]]; then
            printf 'GATE FAIL: %s changes forbidden under autonomy/revive/ (gated elsewhere)\n' "$f"
            rc=1
        fi
    done <<<"$files"

    # 1. bash -n on changed *.sh
    while IFS= read -r f; do
        [[ -n "$f" && "$f" == *.sh ]] || continue
        check_sh "$ref" "$f" || rc=1
    done <<<"$files"

    # 2. python3 -m py_compile on changed *.py
    while IFS= read -r f; do
        [[ -n "$f" && "$f" == *.py ]] || continue
        check_py "$ref" "$f" || rc=1
    done <<<"$files"

    # 3. run tests relevant to changed files
    local has_py=0 has_sh_test=0
    while IFS= read -r f; do
        [[ -n "$f" ]] || continue
        if [[ "$f" == *.py ]]; then
            has_py=1
        elif [[ "$f" == *test_*.sh ]]; then
            has_sh_test=1
        fi
    done <<<"$files"

    # run pytest if any .py files changed
    if [[ "$has_py" == 1 ]]; then
        local dir="$MAIN" testcmd
        local wt="$LANES_ROOT/$id"
        [[ -d "$wt" ]] && dir="$wt"
        if python3 -c 'import pytest' 2>/dev/null; then
            testcmd=(python3 -m pytest autonomy/tests -q)
        else
            testcmd=(python3 -m unittest discover -s autonomy/tests)
        fi
        if (cd "$dir" && "${testcmd[@]}") >"${TMPDIR:-/tmp}/lane-gate-tests.$$" 2>&1; then
            printf 'gate ok: %s (in %s)\n' "${testcmd[*]}" "$dir"
            tail -n 3 "${TMPDIR:-/tmp}/lane-gate-tests.$$"
        else
            printf 'GATE FAIL: %s (in %s)\n%s\n' "${testcmd[*]}" "$dir" "$(cat "${TMPDIR:-/tmp}/lane-gate-tests.$$")"
            rc=1
        fi
        rm -f "${TMPDIR:-/tmp}/lane-gate-tests.$$"
    fi

    # run shell test scripts if any test_*.sh files changed
    if [[ "$has_sh_test" == 1 ]]; then
        local dir="$MAIN"
        local wt="$LANES_ROOT/$id"
        [[ -d "$wt" ]] && dir="$wt"
        local test_script
        for test_script in "$dir"/autonomy/tests/test_*.sh; do
            [[ -f "$test_script" ]] || continue
            if bash "$test_script" >"${TMPDIR:-/tmp}/lane-gate-sh-test.$$" 2>&1; then
                printf 'gate ok: %s (in %s)\n' "$test_script" "$dir"
                tail -n 3 "${TMPDIR:-/tmp}/lane-gate-sh-test.$$"
            else
                printf 'GATE FAIL: %s (in %s)\n%s\n' "$test_script" "$dir" "$(cat "${TMPDIR:-/tmp}/lane-gate-sh-test.$$")"
                rc=1
            fi
            rm -f "${TMPDIR:-/tmp}/lane-gate-sh-test.$$"
        done
    fi

    # 4. whitespace / conflict-marker hygiene
    if ! git -C "$MAIN" diff --check "$MAIN_BRANCH...$ref" >"${TMPDIR:-/tmp}/lane-gate-diffcheck.$$" 2>&1; then
        printf 'GATE FAIL: git diff --check %s...%s\n%s\n' "$MAIN_BRANCH" "$ref" "$(cat "${TMPDIR:-/tmp}/lane-gate-diffcheck.$$")"
        rc=1
    else
        printf 'gate ok: git diff --check %s...%s\n' "$MAIN_BRANCH" "$ref"
    fi
    rm -f "${TMPDIR:-/tmp}/lane-gate-diffcheck.$$"
    rm -rf "$PYTHONPYCACHEPREFIX"

    if [[ "$rc" -ne 0 ]]; then
        err "gate FAILED for $ref"
        exit 1
    fi
    printf 'gate PASS: %s\n' "$ref"
}

in_hourly_run() {
    # best effort: refuse merges from inside an hourly sc-revive run.
    # limits: only the direct parent's cmdline is inspected (a wrapper chain can
    # hide sc-revive), and a caller can unset SC_REVIVE_TRIGGER; this is a
    # seatbelt, not a security boundary — integration is parent-only by policy.
    [[ -n "${SC_REVIVE_TRIGGER:-}" ]] && return 0
    if [[ -r "/proc/$PPID/cmdline" ]] \
        && tr '\0' ' ' < "/proc/$PPID/cmdline" 2>/dev/null | grep -q 'sc-revive'; then
        return 0
    fi
    return 1
}

cmd_merge() {
    local id="${1:-}" ref subject cur
    [[ -n "$id" ]] || die "usage: lane.sh merge <id>"
    ref="$(lane_ref "$id")"
    git -C "$MAIN" show-ref --verify --quiet "refs/heads/$ref" \
        || die "no branch $ref"
    if in_hourly_run; then
        die "refusing to merge from inside an hourly run (SC_REVIVE_TRIGGER set or parent cmdline contains sc-revive); integration is parent-only"
    fi
    cur="$(git -C "$MAIN" symbolic-ref --short HEAD)"
    [[ "$cur" == "$MAIN_BRANCH" ]] || die "$MAIN is on '$cur', not '$MAIN_BRANCH' — check out $MAIN_BRANCH in the main repo first"
    [[ -z "$(git -C "$MAIN" status --porcelain)" ]] || die "$MAIN is dirty; commit or stash before merging"
    cmd_gate "$id"
    subject="$(git -C "$MAIN" log -1 --format=%s "$ref")"
    git -C "$MAIN" merge --no-ff "$ref" -m "merge($ref): $subject"
    printf 'merged %s into %s\n' "$ref" "$MAIN_BRANCH"
}

cmd_clean() {
    local id="${1:-}" ref path
    [[ -n "$id" ]] || die "usage: lane.sh clean <id>"
    ref="$(lane_ref "$id")"
    git -C "$MAIN" show-ref --verify --quiet "refs/heads/$ref" \
        || die "no branch $ref"
    git -C "$MAIN" merge-base --is-ancestor "$ref" "$MAIN_BRANCH" \
        || die "$ref is not merged into $MAIN_BRANCH; refusing to clean"
    path="$LANES_ROOT/$id"
    if git -C "$MAIN" worktree list --porcelain | grep -q "branch refs/heads/$ref"; then
        if ! git -C "$MAIN" worktree remove "$path" 2>/dev/null; then
            err "worktree dirty; forcing removal (uncommitted changes in $path are lost — branch is merged)"
            git -C "$MAIN" worktree remove --force "$path"
        fi
        printf 'removed worktree %s\n' "$path"
    fi
    git -C "$MAIN" branch -d "$ref"
    printf 'deleted branch %s\n' "$ref"
}

usage() {
    cat >&2 <<'EOF'
usage: lane.sh <command> [args]
  new <id>     work tree at ../<id> on branch lane/<id> from main repo HEAD
  status       table of all lane/* branches
  gate <id>    validator gate (bash -n, py_compile, tests, diff --check, no autonomy/revive/)
  merge <id>   gate then merge --no-ff into main (parent-only; refuses in hourly runs)
  clean <id>   remove work tree + delete branch, only if merged into main
EOF
    exit 2
}

case "${1:-}" in
    new)    shift; cmd_new "$@" ;;
    status) shift; cmd_status "$@" ;;
    gate)   shift; cmd_gate "$@" ;;
    merge)  shift; cmd_merge "$@" ;;
    clean)  shift; cmd_clean "$@" ;;
    *)      usage ;;
esac
