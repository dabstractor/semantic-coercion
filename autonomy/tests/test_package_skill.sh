#!/usr/bin/env bash
# Tests for autonomy/package_skill.sh (BACKLOG B17a).
#
#   - package_skill.sh --check reports no drift between the rendered tree and skill/
#   - SKILL.md frontmatter parses (minimal python): name=autonomy-kit, a single-line
#     description of length 1..1024, and allowed-tools omitted
#   - the six byte-copy kit files are byte-identical to autonomy/revive/*
#   - templated copies + SKILL.md carry no unsubstituted @@ placeholders
#
# Run: bash autonomy/tests/test_package_skill.sh   (exit 0 = pass)
set -euo pipefail

TEST_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
AUTONOMY="$TEST_DIR/.."
PKG="$AUTONOMY/package_skill.sh"
SKILL_DIR="$AUTONOMY/skill"
REVIVE="$AUTONOMY/revive"

[[ -x "$PKG" ]] || { echo "FAIL: $PKG not found or not executable" >&2; exit 1; }

FAILED=0
ok() { printf 'ok   - %s\n' "$1"; }
bad() { printf 'FAIL - %s\n' "$1"; FAILED=1; }

# 1 ---------------------------------------------------------------- drift guard
if "$PKG" --check >/dev/null 2>&1; then
  ok "package_skill.sh --check: skill/ matches generation"
else
  bad "package_skill.sh --check reported drift (run package_skill.sh with no args)"
fi

# 2 ------------------------------------------------------- byte-identical copies
BYTE_COPY=(sc-revive.sh sc-revive.service sc-revive.timer models.conf boot.sh status.sh)
for f in "${BYTE_COPY[@]}"; do
  if [[ -f "$SKILL_DIR/$f" && -f "$REVIVE/$f" ]] && cmp -s "$SKILL_DIR/$f" "$REVIVE/$f"; then
    ok "byte-identical copy: $f"
  else
    bad "byte-identical copy: $f differs from revive/ or is missing"
  fi
done

# 3 ------------------------------------------- SKILL.md frontmatter (minimal parser)
FM="$(python3 - "$SKILL_DIR/SKILL.md" <<'PY'
import sys, re
text = open(sys.argv[1]).read()
m = re.match(r'\A---\s*\n(.*?)\n---\s*\n', text, re.S)
if not m:
    print("fm_fatal=no_frontmatter_block"); raise SystemExit
block = m.group(1)
fm = {}
for line in block.splitlines():
    if ':' in line and not line[:1].isspace():
        k, v = line.split(':', 1)
        fm[k.strip()] = v.strip()
desc = fm.get('description', '')
print(f"fm_name={fm.get('name', '')}")
print(f"fm_has_name={1 if 'name' in fm else 0}")
print(f"fm_has_description={1 if 'description' in fm else 0}")
print(f"fm_description_len={len(desc)}")
# number of physical lines the description key occupies (must be a single line)
key_lines = sum(1 for l in block.splitlines() if l.startswith('description:'))
print(f"fm_description_key_lines={key_lines}")
print(f"fm_allowed_tools_present={1 if 'allowed-tools' in fm else 0}")
PY
)"
eval "$FM"

if [[ "${fm_fatal:-}" == "no_frontmatter_block" ]]; then
  bad "SKILL.md has no leading --- frontmatter block"
elif [[ "$fm_has_name" == 1 && "$fm_name" == "autonomy-kit" ]]; then
  ok "SKILL.md frontmatter name = autonomy-kit"
else
  bad "SKILL.md frontmatter name missing or not 'autonomy-kit' (got '$fm_name')"
fi
if [[ "$fm_has_description" == 1 && "$fm_description_len" -ge 1 && "$fm_description_len" -le 1024 && "$fm_description_key_lines" == 1 ]]; then
  ok "SKILL.md description: single line, ${fm_description_len} chars (<= 1024)"
else
  bad "SKILL.md description invalid (has=$fm_has_description len=$fm_description_len keyLines=$fm_description_key_lines)"
fi
if [[ "$fm_allowed_tools_present" == 0 ]]; then
  ok "SKILL.md frontmatter omits allowed-tools (experimental)"
else
  bad "SKILL.md frontmatter declares allowed-tools (spec says omit it)"
fi

# 4 -------------------------------------------------- no unsubstituted @@ placeholders
for f in BRIEF.md GOVERNANCE.md STATE.md metrics.py SKILL.md; do
  if grep -q '@@' "$SKILL_DIR/$f" 2>/dev/null; then
    bad "unsubstituted @@ placeholder left in $f"
  else
    ok "no @@ placeholders: $f"
  fi
done

if [[ "$FAILED" -eq 0 ]]; then
  echo "PASS: test_package_skill"; exit 0
else
  echo "FAIL: test_package_skill"; exit 1
fi