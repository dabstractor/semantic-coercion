#!/usr/bin/env bash
# Tests for autonomy/lane.sh (BACKLOG B3).
#
# Builds a temporary git repo fixture in mktemp -d, copies lane.sh into it as
# autonomy/lane.sh, and exercises:
#   new -> commit in lane -> gate pass -> merge -> clean
#   failing gate: a syntax-broken .sh in the lane must block the merge
#
# Run: bash autonomy/tests/test_lane.sh   (exit 0 = pass)
set -euo pipefail

TEST_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
LANE_SH="$TEST_DIR/../lane.sh"

[[ -f "$LANE_SH" ]] || { echo "FAIL: $LANE_SH not found" >&2; exit 1; }

FAILED=0
ok()   { printf 'ok   - %s\n' "$1"; }
bad()  { printf 'FAIL - %s\n' "$1"; FAILED=1; }
check()      { local d="$1"; shift; if "$@" >/dev/null 2>&1; then ok "$d"; else bad "$d"; fi; }
check_fail() { local d="$1"; shift; if "$@" >/dev/null 2>&1; then bad "$d"; else ok "$d"; fi; }

# ---------------------------------------------------------------- fixture
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
REPO="$TMP/main"
git init -q "$REPO"
git -C "$REPO" symbolic-ref HEAD refs/heads/main
git -C "$REPO" config user.email test@example.com
git -C "$REPO" config user.name test
git -C "$REPO" config commit.gpgsign false
mkdir -p "$REPO/autonomy/tests"
cp "$LANE_SH" "$REPO/autonomy/lane.sh"
cat > "$REPO/autonomy/tests/test_ok.py" <<'PY'
import unittest

class TestOk(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(True)
PY
echo seed > "$REPO/README.md"
git -C "$REPO" add -A
git -C "$REPO" commit -qm "seed"

LANE="$REPO/autonomy/lane.sh"
WT="$TMP/sc-lanes/demo"   # worktree path = <parent of toplevel>/sc-lanes/<id> (lane.sh convention)

# ---------------------------------------------------------------- new
check      "new demo creates worktree+branch"        bash "$LANE" new demo
check      "worktree path exists"                     test -d "$WT"
check_fail "new demo refuses duplicate id"           bash "$LANE" new demo

# ------------------------------------------------- commit in the lane
cat > "$WT/autonomy/feature.sh" <<'SH'
#!/usr/bin/env bash
echo feature
SH
cat > "$WT/autonomy/helper.py" <<'PY'
def helper():
    return 42
PY
git -C "$WT" add -A
git -C "$WT" commit -qm "lane demo: feature.sh + helper.py"

# ---------------------------------------------------------------- status
if bash "$LANE" status | grep -q 'lane/demo'; then ok "status lists lane/demo"; else bad "status lists lane/demo"; fi
if bash "$LANE" status | grep -q "$WT"; then ok "status shows worktree path"; else bad "status shows worktree path"; fi

# ---------------------------------------------------------------- gate pass
check "gate demo passes" bash "$LANE" gate demo

# ---------------------------------------------------------------- merge
check "merge demo succeeds" bash "$LANE" merge demo
check "lane/demo is ancestor of main" git -C "$REPO" merge-base --is-ancestor lane/demo main
if git -C "$REPO" log -1 --format=%s main | grep -q '^merge(lane/demo): '; then
    ok "merge commit message format"
else
    bad "merge commit message format"
fi
check "new unmerged creates lane" bash "$LANE" new unmerged
echo wip > "$TMP/sc-lanes/unmerged/wip.txt"
git -C "$TMP/sc-lanes/unmerged" add -A
git -C "$TMP/sc-lanes/unmerged" commit -qm "unmerged work"
check_fail "clean of unmerged lane is refused" bash "$LANE" clean unmerged

# ---------------------------------------------------------------- clean
check "clean demo removes worktree+branch" bash "$LANE" clean demo
check_fail "branch lane/demo deleted"      git -C "$REPO" show-ref --verify --quiet refs/heads/lane/demo
check_fail "worktree gone from git"       test -e "$WT"

# ------------------------------------------------- failing gate blocks merge
check "new broken creates lane" bash "$LANE" new broken
printf '#!/usr/bin/env bash\nif true; then\n  echo unterminated\n' > "$TMP/sc-lanes/broken/autonomy/bad.sh"
git -C "$TMP/sc-lanes/broken" add -A
git -C "$TMP/sc-lanes/broken" commit -qm "lane broken: syntax-broken sh"
if bash "$LANE" gate broken >"$TMP/gate-broken.log" 2>&1; then
    bad "gate broken must fail"
else
    ok "gate broken fails (non-zero)"
fi
if grep -q 'GATE FAIL' "$TMP/gate-broken.log"; then ok "gate reports reasons"; else bad "gate reports reasons"; fi
check_fail "merge broken refused (gate fails)" bash "$LANE" merge broken
check_fail "lane/broken NOT merged into main"  git -C "$REPO" merge-base --is-ancestor lane/broken main

# ---------------------------------------------------------------- summary
if [[ "$FAILED" -ne 0 ]]; then
    echo "test_lane.sh: FAILURES" >&2
    exit 1
fi
echo "test_lane.sh: all tests passed"
