#!/usr/bin/env bash
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ERRORS=0

pass() { echo "[PASS] $1"; }
fail() { echo "[FAIL] $1"; ERRORS=$((ERRORS + 1)); }
warn() { echo "[WARN] $1"; }
info() { echo "[INFO] $1"; }

echo "=== Script Editor Lint ==="

# 1. bash -n on all .sh files
echo ""
echo "--- bash syntax check ---"
while IFS= read -r -d '' f; do
    if bash -n "$f" 2>/dev/null; then
        pass "$f"
    else
        fail "$f: bash -n failed"
        bash -n "$f" 2>&1 || true
    fi
done < <(find "$REPO_ROOT" \
    -not -path "$REPO_ROOT/dist/*" \
    -not -path "$REPO_ROOT/.git/*" \
    -name "*.sh" -print0)

# 2. Python syntax check via compile() (no .pyc written)
echo ""
echo "--- python syntax check ---"
while IFS= read -r -d '' f; do
    if python3 -c "
import ast, sys
try:
    with open('$f') as fh:
        source = fh.read()
    compile(source, '$f', 'exec')
    sys.exit(0)
except SyntaxError as e:
    print(f'SyntaxError: {e}', file=sys.stderr)
    sys.exit(1)
" 2>/dev/null; then
        pass "$f"
    else
        fail "$f: python syntax error"
        python3 -c "
import ast, sys
try:
    with open('$f') as fh:
        source = fh.read()
    compile(source, '$f', 'exec')
except SyntaxError as e:
    print(f'  SyntaxError: {e}', file=sys.stderr)
" 2>&1 || true
    fi
done < <(find "$REPO_ROOT/src" "$REPO_ROOT/tests" "$REPO_ROOT/templates" \
    -not -path "$REPO_ROOT/dist/*" \
    -not -path "$REPO_ROOT/.git/*" \
    -name "*.py" -print0)

# 3. node --check on .js files if node exists
echo ""
echo "--- javascript syntax check ---"
if command -v node &>/dev/null; then
    while IFS= read -r -d '' f; do
        if node --check "$f" 2>/dev/null; then
            pass "$f"
        else
            fail "$f: node --check failed"
            node --check "$f" 2>&1 || true
        fi
    done < <(find "$REPO_ROOT/src" "$REPO_ROOT/templates" \
        -not -path "$REPO_ROOT/dist/*" \
        -not -path "$REPO_ROOT/.git/*" \
        -name "*.js" -print0)
else
    warn "node not found; skipping JS syntax check"
fi

# 4. JSON validation
echo ""
echo "--- JSON validation ---"
MANIFEST="$REPO_ROOT/src/script_editor/web/manifest.webmanifest"
if [[ -f "$MANIFEST" ]]; then
    if python3 -m json.tool "$MANIFEST" > /dev/null 2>&1; then
        pass "manifest.webmanifest"
    else
        fail "manifest.webmanifest: invalid JSON"
    fi
fi
TEMPLATES_JSON="$REPO_ROOT/dist/templates.json"
if [[ -f "$TEMPLATES_JSON" ]]; then
    if python3 -m json.tool "$TEMPLATES_JSON" > /dev/null 2>&1; then
        pass "dist/templates.json"
    else
        fail "dist/templates.json: invalid JSON"
    fi
fi

# 5. CRLF check
echo ""
echo "--- CRLF check ---"
CRLF_FOUND=false
while IFS= read -r -d '' f; do
    if python3 -c "
import sys
with open('$f', 'rb') as fh:
    content = fh.read()
if b'\\r\\n' in content:
    sys.exit(1)
sys.exit(0)
" 2>/dev/null; then
        : # ok
    else
        fail "$f: CRLF line endings found"
        CRLF_FOUND=true
    fi
done < <(find "$REPO_ROOT" \
    -not -path "$REPO_ROOT/.git/*" \
    -not -path "$REPO_ROOT/dist/*" \
    -type f \( -name "*.py" -o -name "*.sh" -o -name "*.js" -o -name "*.css" -o -name "*.html" -o -name "*.yml" -o -name "*.md" \) \
    -print0)
if [[ "$CRLF_FOUND" == false ]]; then
    pass "no CRLF line endings"
fi

# 6. Executable bit check on scripts/*.sh and termux/*.sh
echo ""
echo "--- executable bit check ---"
for f in "$REPO_ROOT/scripts/"*.sh "$REPO_ROOT/termux/"*.sh; do
    [[ -f "$f" ]] || continue
    if [[ -x "$f" ]]; then
        pass "$f is executable"
    else
        fail "$f: not executable (chmod +x)"
    fi
done

# 7. External URL check in web/ files (excluding SVG namespace)
echo ""
echo "--- external URL check in web/ ---"
WEB_DIR="$REPO_ROOT/src/script_editor/web"
while IFS= read -r -d '' f; do
    # Allow http://www.w3.org/2000/svg (SVG namespace)
    if grep -qP 'https?://' "$f" 2>/dev/null; then
        BAD=$(grep -P 'https?://' "$f" | grep -v 'www\.w3\.org/2000/svg' || true)
        if [[ -n "$BAD" ]]; then
            fail "$f: external URL(s) found"
            echo "$BAD" | head -5
        else
            pass "$f: only SVG namespace URLs"
        fi
    else
        pass "$f: no external URLs"
    fi
done < <(find "$WEB_DIR" -type f \( -name "*.html" -o -name "*.js" -o -name "*.css" \) -print0)

# 8. Root-relative path check in web/ files (paths starting with /)
echo ""
echo "--- root-relative path check in web/ ---"
while IFS= read -r -d '' f; do
    if grep -qP '(?:href|src|url)\s*=\s*["\x27]/[^/]' "$f" 2>/dev/null; then
        fail "$f: root-relative path found (use relative paths)"
        grep -P '(?:href|src|url)\s*=\s*["\x27]/[^/]' "$f" | head -3
    else
        pass "$f: no root-relative paths"
    fi
done < <(find "$WEB_DIR" -type f \( -name "*.html" -o -name "*.js" -o -name "*.css" \) -print0)

# 9. Hardcoded /data/data/com.termux check (excluding the lint script itself)
echo ""
echo "--- hardcoded Termux path check ---"
LINT_SCRIPT="$(realpath "${BASH_SOURCE[0]}")"
HARDCODED_FOUND=false
while IFS= read -r -d '' f; do
    REAL_F="$(realpath "$f" 2>/dev/null || echo "$f")"
    [[ "$REAL_F" == "$LINT_SCRIPT" ]] && continue
    if grep -q '/data/data/com\.termux' "$f" 2>/dev/null; then
        fail "$f: hardcoded /data/data/com.termux path"
        HARDCODED_FOUND=true
    fi
done < <(find "$REPO_ROOT" \
    -not -path "$REPO_ROOT/.git/*" \
    -not -path "$REPO_ROOT/dist/*" \
    -type f \( -name "*.py" -o -name "*.sh" -o -name "*.js" -o -name "*.yml" \) \
    -print0)
if [[ "$HARDCODED_FOUND" == false ]]; then
    pass "no hardcoded Termux paths"
fi

# 10. shellcheck (optional)
echo ""
echo "--- shellcheck (optional) ---"
if command -v shellcheck &>/dev/null; then
    while IFS= read -r -d '' f; do
        if shellcheck "$f" 2>/dev/null; then
            pass "$f"
        else
            warn "$f: shellcheck warnings"
        fi
    done < <(find "$REPO_ROOT/scripts" "$REPO_ROOT/termux" \
        -name "*.sh" -print0)
else
    info "shellcheck not installed; skipping (optional)"
fi

# 11. ruff (optional)
echo ""
echo "--- ruff (optional) ---"
if command -v ruff &>/dev/null; then
    if ruff check "$REPO_ROOT/src" "$REPO_ROOT/tests" 2>/dev/null; then
        pass "ruff"
    else
        warn "ruff reported issues"
    fi
else
    info "ruff not installed; skipping (optional)"
fi

echo ""
echo "=== Lint complete: $ERRORS error(s) ==="
[[ "$ERRORS" -eq 0 ]] || exit 1
