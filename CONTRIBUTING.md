# Contributing to Script Editor

Thank you for your interest in contributing!

## Development Setup

```bash
git clone https://github.com/K1LLLAGT/script-editor.git
cd script-editor
export PYTHONPATH=src
python3 -m script_editor --version
```

Or use the dev script:

```bash
./scripts/dev.sh
```

## Code Style

- **Languages**: Bash, Python 3 stdlib only, vanilla JS/HTML/CSS.
  No external dependencies, no pip packages, no npm.
- **Line endings**: LF everywhere (`.editorconfig` and `.gitattributes` enforce this).
- **Shebangs**: `#!/usr/bin/env bash`, `#!/usr/bin/env python3`, etc.
  Never hardcode `/data/data/com.termux` or any absolute Termux path.
- **Indentation**: 4 spaces for Python and Bash; 4 spaces for JS/CSS.
- **No inline scripts** in HTML files (enforced by CSP).
- **Relative paths** in `src/script_editor/web/` — no root-relative `/...` paths.

## Making Changes

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make your changes.
4. Run lint: `./scripts/lint.sh`
5. Run tests: `./scripts/test.sh`
6. Run build: `./scripts/build.sh`
7. Commit with a descriptive message.
8. Open a pull request.

## Running Tests

```bash
./scripts/test.sh
```

Tests use Python's built-in `unittest` only. No pytest, no external test libs.

## Lint

```bash
./scripts/lint.sh
```

Checks: `bash -n`, Python `compile()`, `node --check`, CRLF, executable bits,
external URLs, root-relative paths, hardcoded Termux paths.

## Build

```bash
./scripts/build.sh
```

Produces `dist/script-editor-VERSION.tar.gz`, `.zip`, `dist/web/`, and
`SHA256SUMS.txt`.

## Writing Tests

- Tests live in `tests/`.
- Use `tempfile.TemporaryDirectory()` for file operations — never hardcode paths.
- Never open a real browser or take a real wake lock.
- Server tests use port `0` (auto-assign) and `no_wakelock=True`.
- Tests must pass on Ubuntu CI (not just Termux).

## Reporting Issues

Use the GitHub issue tracker with the provided templates.
See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community standards.

## License

By contributing, you agree that your contributions will be licensed under the
[MIT License](LICENSE).
