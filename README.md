# Script Editor

[![CI](https://github.com/K1LLLAGT/script-editor/actions/workflows/ci.yml/badge.svg)](https://github.com/K1LLLAGT/script-editor/actions/workflows/ci.yml)
[![Pages](https://github.com/K1LLLAGT/script-editor/actions/workflows/pages.yml/badge.svg)](https://github.com/K1LLLAGT/script-editor/actions/workflows/pages.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-blue.svg)](https://www.python.org/)

A Termux-native script editor with a full web UI — edit, validate, run, and
export Bash/Python/Node scripts from your Android device without leaving Termux.

## Features

- **Dual-mode**: Termux server mode (local HTTP + browser) and standalone
  offline browser mode (IndexedDB storage).
- **Script lifecycle**: create, edit, save, delete, validate, run, export.
- **Versioned backups**: automatic backups on every save with configurable pruning.
- **Syntax validation**: server-side `bash -n`, Python `compile()`, `node --check`;
  client-side heuristics in standalone mode.
- **Script execution**: run scripts from the browser with output capture,
  timeout, and kill-on-timeout.
- **Templates**: Bash basic, Bash Termux notify, Python CLI, Node CLI.
- **Export**: copy to `/sdcard/Download` or install to `$PREFIX/bin` with
  shebang rewrite.
- **PWA / offline**: service worker caches the app shell for offline use.
- **Security**: session tokens, one-time launch codes, Host/Origin validation,
  path traversal protection, CSP, 0600 state files.
- **Touch-friendly**: min 44px buttons, responsive layout.

## Quick Start

```bash
# Clone
git clone https://github.com/K1LLLAGT/script-editor.git
cd script-editor

# Install to Termux
bash termux/install.sh

# Run
script-editor
```

The server starts, prints a one-time URL, and opens your browser automatically
(via `termux-open-url` or `am start`).

## Development (without install)

```bash
export PYTHONPATH=src
python3 -m script_editor serve --no-open
# or
./scripts/dev.sh
```

## CLI

```
script-editor [OPTIONS] [SUBCOMMAND]

Subcommands:
  serve      Start the web UI server (default)
  stop       Stop a running server
  new        Create a new script
  edit       Open a script in $EDITOR
  list       List all scripts
  save       Import a file as a script
  validate   Check syntax of a script
  run        Run a script (with confirmation)
  export     Export: --sdcard or --bin
  backups    List or restore backups
  doctor     Check environment health
```

### Serve flags

| Flag | Description |
|------|-------------|
| `--host HOST` | Bind address (default `127.0.0.1`) |
| `--port PORT` | Port (default `8765`) |
| `--lan` | Allow LAN access (binds `0.0.0.0`) |
| `--open` | Force open browser |
| `--no-open` | Never open browser |
| `--no-wakelock` | Skip `termux-wake-lock` |
| `--new-instance` | Start a second instance |

### Examples

```bash
# Validate a script
script-editor validate myscript.sh

# Run with confirmation skip
script-editor run myscript.sh --yes

# Export to PATH
script-editor export myscript.sh --bin

# Install from an existing file
script-editor save ~/myscript.sh

# Check environment
script-editor doctor
```

## Security Highlights

- Binds to `127.0.0.1` by default (loopback only).
- Session tokens use `secrets.token_urlsafe(32)`.
- One-time launch codes expire in 60 seconds.
- Host/Origin header validation prevents DNS rebinding.
- Path traversal protection on all file operations.
- Strict CSP — no external resources, no inline scripts.
- State files written at mode `0600`.

See [SECURITY.md](SECURITY.md) for the full security model.

## Repository Layout

```
src/script_editor/   Python package (server, CLI, storage, validator, runner)
src/script_editor/web/  Web UI (HTML/CSS/JS, service worker, manifest)
templates/           Script templates
termux/              install.sh, uninstall.sh, launcher.sh, shortcut.sh
scripts/             dev.sh, test.sh, lint.sh, build.sh, release.sh
tests/               unittest test suite
docs/                Architecture, usage, development guides
```

## Roadmap

- Syntax highlighting (CodeMirror-free, pure CSS/JS approach)
- File rename support
- Multi-tab editor
- Script scheduling via `crond`
- SSH remote script sync

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Code of conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE) — Copyright (c) 2026 K1LLLAGT
