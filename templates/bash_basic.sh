#!/usr/bin/env bash
set -euo pipefail

SCRIPT_NAME="$(basename "$0")"

usage() {
    cat <<EOF
Usage: $SCRIPT_NAME [OPTIONS] [ARGS...]

Options:
  -h, --help     Show this help message and exit
  -v, --verbose  Enable verbose output
EOF
}

VERBOSE=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        -h|--help)
            usage
            exit 0
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        --)
            shift
            break
            ;;
        -*)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
        *)
            break
            ;;
    esac
done

main() {
    if [[ "$VERBOSE" == true ]]; then
        echo "Verbose mode enabled"
    fi
    echo "Hello from $SCRIPT_NAME"
}

main "$@"
