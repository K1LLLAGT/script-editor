#!/usr/bin/env bash
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$REPO_ROOT/src"
export SCRIPT_EDITOR_DEBUG=1
exec python3 -m script_editor serve --no-open "$@"
