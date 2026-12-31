# CLAUDE.md — Rules for future Claude sessions

## Allowed languages
- **Bash** (scripts, CI, build tooling)
- **Python 3 stdlib only** — no pip packages, no third-party imports
- **Vanilla JS/HTML/CSS** — no frameworks, no bundlers, no CDN links

## Dual-mode constraints
The web UI operates in two modes:

1. **Termux server mode**: Python `ThreadingHTTPServer` serves the UI locally.
   The browser authenticates with `X-Script-Editor-Token`. All file I/O goes
   through the server's Python API.

2. **Standalone browser mode**: No server. Files live in IndexedDB (or
   localStorage as fallback). `validate` uses client-side heuristics only.
   `run` is not available.

Code must work correctly in both modes. `detectMode()` in `storage-adapter.js`
probes `/api/health` to decide.

## Asset paths in web/
All paths in `src/script_editor/web/` must be **strictly relative** (e.g.,
`./styles.css`, not `/styles.css`). Root-relative paths break GitHub Pages
deployment under a sub-path.

## Shebang rule
- All scripts use `#!/usr/bin/env bash` or `#!/usr/bin/env python3` etc.
- **Never** hardcode `/data/data/com.termux` or any absolute Termux path in
  source files.
- `install.sh` and `export_bin()` rewrite shebangs to absolute interpreter
  paths at install/export time, not in the source.

## Headless tests
- Never open a real browser in tests.
- Never take a real wake lock in tests (mock subprocess.run).
- Use `tempfile.TemporaryDirectory()` for all file operations in tests.
- Tests must run on any POSIX system (CI on Ubuntu), not just Termux.
- Server tests use port 0 (auto-assign) and `no_wakelock=True`.

## Exact commands
```
./scripts/lint.sh      # bash -n, python compile(), node --check, CRLF, etc.
./scripts/test.sh      # python3 -m unittest discover -s tests -v
./scripts/build.sh     # generates dist/ with archives and web assets
```

## Security rules
- No inline scripts in HTML (CSP `script-src 'self'`).
- No external resources (fonts, CDN, analytics) in any web file.
- Validate Host and Origin headers on every request.
- Use `secrets.compare_digest` for token comparison.
- State files at mode 0600.

## Never commit
- Tokens, API keys, passwords.
- Files matching `.env`, `server*.json`.
- Hardcoded user home paths.

## Never push without user confirmation.
