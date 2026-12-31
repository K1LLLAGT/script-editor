# Development Guide

## Prerequisites

- Python 3.9+ (3.14 on Termux)
- bash 5+
- node (optional, for JS validation)

No pip packages required. The entire project uses Python stdlib only.

## Repository Layout

```
src/script_editor/       Python package
  __init__.py            Version constant
  __main__.py            Entry point: python3 -m script_editor
  cli.py                 argparse CLI, all subcommands
  config.py              Centralized config, env overrides
  opener.py              Browser opening, wake lock, server state
  storage.py             Atomic saves, backups, exports, traversal guard
  templates.py           Template loading
  validator.py           Syntax validation (bash/python/js)
  runner.py              Script execution (CLI and web modes)
  server.py              ThreadingHTTPServer, REST API
  web/                   Web UI (served as static files by server.py)
    index.html
    styles.css
    app.js
    storage-adapter.js
    validator-client.js
    sw.js
    manifest.webmanifest
    icon.svg

templates/               Script templates (read by templates.py)
scripts/                 dev/test/lint/build/release scripts
termux/                  Termux-specific install/launcher scripts
tests/                   unittest test suite
docs/                    This documentation
```

## Running in Dev Mode

```bash
# Start server without opening browser
./scripts/dev.sh

# Or manually:
export PYTHONPATH=src
python3 -m script_editor serve --no-open --port 8765
```

The web UI is at `http://127.0.0.1:8765`. To authenticate, check the terminal
output for the launch URL or use the session token printed in `server.json`.

## Running Tests

```bash
./scripts/test.sh
# or
export PYTHONPATH=src
python3 -m unittest discover -s tests -v
```

Each test module is independent. Tests use `tempfile.TemporaryDirectory()` for
isolation. Server tests use port 0 (auto-assign) and `no_wakelock=True`.

## Lint

```bash
./scripts/lint.sh
```

If shellcheck or ruff are installed, they run automatically. Otherwise, a
notice is printed and the lint passes without them.

## Adding a Template

1. Add a file to `templates/`.
2. Add an entry to `TEMPLATE_METADATA` in `src/script_editor/templates.py`.
3. Add a test case in `tests/test_templates.py`.

## Adding an API Endpoint

1. Add a handler in `ScriptEditorHandler._handle_api_get` or `_handle_api_post`
   in `src/script_editor/server.py`.
2. All handlers must check `self._check_host()` (done by `do_GET`/`do_POST`)
   and the token (done before calling the handler).
3. Write a test in `tests/test_server.py`.

## Style Notes

- Python: 4-space indent, type annotations optional.
- Bash: 4-space indent, `set -euo pipefail`, `"${VAR}"` quoting.
- JS: 4-space indent, `"use strict"`, ES2020 features OK (no bundler).
- CSS: 4-space indent, BEM-ish class names, CSS custom properties for theming.
