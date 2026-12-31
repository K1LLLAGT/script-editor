#!/usr/bin/env bash
set -euo pipefail

PREFIX="${PREFIX:-/usr}"
BIN_DIR="$PREFIX/bin"
INSTALL_DIR="${HOME}/.local/share/script-editor"
DATA_DIR="${HOME}/.script-editor"
PURGE=false

for arg in "$@"; do
    case "$arg" in
        --purge) PURGE=true ;;
    esac
done

echo "=== Script Editor Uninstall ==="

# Stop running instances
if command -v script-editor &>/dev/null 2>&1; then
    script-editor stop --all 2>/dev/null || true
fi

# Remove launcher
if [[ -f "$BIN_DIR/script-editor" ]]; then
    rm "$BIN_DIR/script-editor"
    echo "Removed $BIN_DIR/script-editor"
fi

# Remove install dir
if [[ -L "$INSTALL_DIR" ]]; then
    rm "$INSTALL_DIR"
    echo "Removed symlink $INSTALL_DIR (editable install; repo not deleted)"
elif [[ -d "$INSTALL_DIR" ]]; then
    rm -rf "$INSTALL_DIR"
    echo "Removed $INSTALL_DIR"
fi

# Data directory
if [[ -d "$DATA_DIR" ]]; then
    if [[ "$PURGE" == true ]]; then
        rm -rf "$DATA_DIR"
        echo "Removed $DATA_DIR"
    else
        echo -n "Remove $DATA_DIR (scripts and backups)? [y/N] "
        read -r answer
        if [[ "$answer" =~ ^[Yy]$ ]]; then
            rm -rf "$DATA_DIR"
            echo "Removed $DATA_DIR"
        else
            echo "Kept $DATA_DIR"
        fi
    fi
fi

echo "=== Uninstall complete ==="
