#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
INSTALL_DIR="${HOME}/.local/share/script-editor"
PREFIX="${PREFIX:-/usr}"
BIN_DIR="$PREFIX/bin"
EDITABLE=false

for arg in "$@"; do
    case "$arg" in
        --editable) EDITABLE=true ;;
    esac
done

echo "=== Script Editor Install ==="

# Check python3
if ! command -v python3 &>/dev/null; then
    echo "ERROR: python3 not found. Install with: pkg install python" >&2
    exit 1
fi

# Check bash
if ! command -v bash &>/dev/null; then
    echo "ERROR: bash not found." >&2
    exit 1
fi

# Install package files
if [[ "$EDITABLE" == true ]]; then
    echo "Editable install: symlinking $REPO_ROOT -> $INSTALL_DIR"
    mkdir -p "$(dirname "$INSTALL_DIR")"
    if [[ -L "$INSTALL_DIR" ]]; then
        rm "$INSTALL_DIR"
    fi
    ln -s "$REPO_ROOT" "$INSTALL_DIR"
else
    echo "Installing to $INSTALL_DIR"
    mkdir -p "$INSTALL_DIR"
    cp -r "$REPO_ROOT/src/script_editor" "$INSTALL_DIR/"
    cp -r "$REPO_ROOT/templates" "$INSTALL_DIR/"
    cp "$REPO_ROOT/VERSION" "$INSTALL_DIR/"
fi

# Install launcher
LAUNCHER_SRC="$SCRIPT_DIR/launcher.sh"
LAUNCHER_DST="$BIN_DIR/script-editor"
mkdir -p "$BIN_DIR"
cp "$LAUNCHER_SRC" "$LAUNCHER_DST"

# Rewrite INSTALL_DIR placeholder
sed -i "s|__INSTALL_DIR__|${INSTALL_DIR}/src|g" "$LAUNCHER_DST"

# Rewrite shebang to absolute bash path
BASH_PATH="$(command -v bash)"
sed -i "1s|.*|#!${BASH_PATH}|" "$LAUNCHER_DST"
chmod +x "$LAUNCHER_DST"

echo "Installed launcher: $LAUNCHER_DST"

# Create data directories
mkdir -p "${HOME}/.script-editor/scripts"
mkdir -p "${HOME}/.script-editor/backups"
echo "Created ~/.script-editor/{scripts,backups}"

# Check /sdcard
if [[ ! -d /sdcard ]]; then
    echo "NOTE: /sdcard not found. Run 'termux-setup-storage' to enable file export to Downloads."
fi

# Termux:Widget instructions
echo ""
echo "=== Termux:Widget (optional) ==="
echo "To add a home screen shortcut:"
echo "  mkdir -p ~/.shortcuts"
echo "  cp '$SCRIPT_DIR/shortcut.sh' ~/.shortcuts/Script\\ Editor.sh"
echo "  chmod +x ~/.shortcuts/Script\\ Editor.sh"

# Run doctor (warnings don't fail install)
echo ""
echo "=== Running doctor ==="
"$LAUNCHER_DST" doctor || true

echo ""
echo "=== Install complete ==="
echo "Run: script-editor"
