#!/usr/bin/env python3
"""A minimal Python CLI template."""
import argparse
import sys


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument("args", nargs="*", help="Positional arguments")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.verbose:
        print("Verbose mode enabled", file=sys.stderr)
    print("Hello from Python CLI")
    return 0


if __name__ == "__main__":
    sys.exit(main())
