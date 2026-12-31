# Architecture

## Overview

Script Editor is a single-process Python application that serves a web UI over
a local HTTP server. The browser communicates with the server via a JSON REST
API authenticated by a per-session token.

## Components

```
┌─────────────────────────────────────────────────────────┐
│  Termux process: python3 -m script_editor               │
│                                                         │
│  cli.py         Argument parsing, subcommand dispatch   │
│  server.py      ThreadingHTTPServer, REST API handlers  │
│  storage.py     Atomic file I/O, backups, exports       │
│  validator.py   bash -n, compile(), node --check        │
│  runner.py      Subprocess execution with timeout       │
│  templates.py   Load templates from templates/          │
│  opener.py      Browser opening, wake lock, state files │
│  config.py      Centralized configuration               │
└─────────────────────────────────────────────────────────┘
         │  HTTP  │
         ▼        ▼
┌────────────────────┐
│  Browser           │
│  app.js            │  ES module, main app logic
│  storage-adapter.js│  Termux/Standalone adapter factory
│  validator-client.js│ Advisory client-side hints
│  sw.js             │  Service worker, offline shell
│  styles.css        │  Dark/light theme, responsive layout
│  index.html        │  Single-page app shell
└────────────────────┘
```

## Request Flow (Termux mode)

1. `script-editor` starts, generates a session token.
2. Server writes `~/.script-editor/server.json` (mode 0600) with PID, port,
   token.
3. Server mints a one-time launch code and opens
   `http://127.0.0.1:8765/open?code=<code>` in the browser.
4. `/open` validates the code, redirects to `./#token=<session_token>`.
5. `app.js` extracts the token from the URL hash, stores it in `sessionStorage`,
   removes it from the URL.
6. `storage-adapter.js` probes `/api/health`, gets mode `"termux"`, verifies
   the token against `/api/session`.
7. All subsequent API calls include `X-Script-Editor-Token: <token>`.

## Security Layers

1. **Loopback binding** — default `127.0.0.1`.
2. **Host header validation** — prevents DNS rebinding.
3. **Origin header validation** — prevents CSRF from other tabs.
4. **Session token** — `secrets.token_urlsafe(32)`, compared with
   `secrets.compare_digest`.
5. **One-time launch codes** — 60-second TTL, consumed on first use.
6. **Path traversal protection** — `_resolve_safe()` in `storage.py`.
7. **CSP** — `script-src 'self'`, no inline scripts.
8. **Log redaction** — query strings stripped before logging.

## Standalone Mode

When no server is reachable at `./api/health`, `storage-adapter.js` returns
`"standalone"` mode and creates a `StandaloneAdapter` backed by IndexedDB
(localStorage fallback). Script execution is unavailable; validation uses
`validator-client.js` heuristics only.

## File Storage

All scripts live in `~/.script-editor/scripts/`. Backups go to
`~/.script-editor/backups/` with timestamps in ISO 8601 format.
Atomic writes use a `.tmp` file + `os.replace()`. Executable bits are
preserved across saves.

## Configuration

All configuration is in `config.py`. Environment variables override defaults:

| Variable | Default |
|----------|---------|
| `SCRIPT_EDITOR_HOME` | `~/.script-editor` |
| `SCRIPT_EDITOR_DATA` | (auto-detected) |
| `SCRIPT_EDITOR_NO_OPEN` | `""` |
| `PREFIX` | `/usr` |
