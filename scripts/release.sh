#!/usr/bin/env bash
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(cat "$REPO_ROOT/VERSION")"

echo "=== Release check for v$VERSION ==="

# Clean tree check
if ! git -C "$REPO_ROOT" diff --quiet HEAD; then
    echo "ERROR: Uncommitted changes" >&2
    exit 1
fi

# CHANGELOG entry check
if ! grep -q "\\[$VERSION\\]" "$REPO_ROOT/CHANGELOG.md"; then
    echo "ERROR: No CHANGELOG.md entry for [$VERSION]" >&2
    exit 1
fi

echo "Running lint..."
"$REPO_ROOT/scripts/lint.sh"

echo "Running tests..."
"$REPO_ROOT/scripts/test.sh"

echo "Running build..."
"$REPO_ROOT/scripts/build.sh"

echo ""
echo "=== All checks passed. To release: ==="
echo "  git tag -a v$VERSION -m \"Release v$VERSION\""
echo "  git push origin v$VERSION"
