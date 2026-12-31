#!/usr/bin/env bash
set -euo pipefail

TITLE="${1:-Script Editor}"
MESSAGE="${2:-Script finished}"

notify() {
    local title="$1"
    local message="$2"
    if command -v termux-notification &>/dev/null; then
        termux-notification --title "$title" --content "$message"
    elif command -v termux-toast &>/dev/null; then
        termux-toast "$title: $message"
    else
        echo "$title: $message"
    fi
}

main() {
    echo "Running task..."
    # Your task here

    notify "$TITLE" "$MESSAGE"
}

main "$@"
