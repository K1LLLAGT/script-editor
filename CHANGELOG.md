# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Nothing yet.

## [0.1.7] - 2026-12-31

### Added
- AI Write: toolbar button opens a guided modal — describe the script, pick language and target environment, add optional requirements, then click Generate. The Anthropic API (claude-haiku-4-5) produces a complete, shebang'd, ready-to-run script. Result can be copied to clipboard, inserted into the current file, or dropped into a new script. Requires `ANTHROPIC_API_KEY` env var on the server.

## [0.1.6] - 2026-12-31

### Changed
- Added visible text labels to all previously icon-only toolbar buttons (Args, Find, Exec, Backups, Export, Delete, Download).
- Mobile toolbar wraps into two rows instead of horizontal scroll; tap targets enlarged to 40 px; font-size control hidden on small screens to reclaim space.

## [0.1.5] - 2026-12-31

### Added
- Syntax highlighting for Bash, Python, and JavaScript (overlay tokenizer, `highlighter.js`).
- Command palette (Ctrl+K) for quick file open and editor actions (`command-palette.js`).
- File tabs: open multiple scripts simultaneously with per-tab state (content, cursor, scroll).
- Run-with-arguments bar: toggle below editor, shell-parsed args forwarded to script subprocess.
- Find in files: sidebar search panel using new `GET /api/search?q=TERM` endpoint (caps 50 matches/file, 200 total).
- `--run-args` flag on `script-editor run` CLI subcommand.

## [0.1.3] - 2026-12-31

### Changed
- Full UI overhaul: inline SVG icon library replaces all emoji buttons; toolbar redesigned with grouped pill-shaped button containers; deeper `#0e0e12` background with `#7b6ef6` indigo-purple accent; modal sections with header/body/actions dividers; export modal uses card-style radio options; sidebar widened to 240 px.

## [0.1.2] - 2026-12-31

### Changed
- Web UI redesign: new Obsidian dark palette (`#111113` background, `#9583ff` violet accent), tighter layout (44 px header, 220 px sidebar, 24 px status bar), frosted-glass modals, dimmed line numbers, left-border toast style, smooth mobile slide animation, and updated `theme-color` meta.

## [0.1.1] - 2026-12-31

### Fixed
- Mobile layout: added hamburger menu button and slide-over sidebar at ≤480 px viewports.
- `export_bin` now auto-detects interpreter from shebang/extension for `.sh`, `.py`, and `.js` scripts; raises `FileNotFoundError` if interpreter is not installed.
- Path traversal in `make_backup`, `restore_backup`, CLI `new`, and `POST /api/new` (now returns 403).
- `run_web` switched to thread-based incremental reading; output is capped in-flight without buffering the full stream.
- localStorage crash drafts: editor changes are auto-saved and offered for restore on next open.
- Backup name collision between `a.sh` and `a.b.sh` fixed by using `name~timestamp` format.
- Server-stopped screen shown when page loads on a loopback address with no server running.
- Service worker version (`sw.js`) now injected by the server and by `build.sh` instead of defaulting to `"0.1.0"`.
- Web UI: backups panel, export panel (sdcard/bin with overwrite confirmation), and executable toggle.
- Inline `style=` attributes removed from `index.html`; rules moved to `styles.css` to satisfy CSP `style-src 'self'`.
- `_check_host` now correctly accepts `[::1]:port` IPv6 loopback Host headers.
- GitHub Actions workflows updated to `checkout@v7`, `setup-python@v7`, `configure-pages@v6`, `upload-pages-artifact@v5`, `deploy-pages@v5`.
- `CODE_OF_CONDUCT.md` enforcement contact updated to a working email address.

## [0.1.0] - 2026-12-31

### Added
- Initial release of Script Editor.
- Web UI served by a local Python HTTP server (`ThreadingHTTPServer`).
- Termux-native launcher with `termux-open-url` / `am start` browser opening.
- Dual-mode operation: Termux server mode and standalone offline browser mode.
- Session token authentication via `X-Script-Editor-Token` header.
- One-time launch codes (`/open?code=...`) for secure browser handoff.
- Atomic file saves with LF normalization and mode preservation.
- Automatic versioned backups with configurable pruning (default 20 per script).
- Backup restore via web UI and CLI.
- Server-side syntax validation: `bash -n`, Python `compile()`, `node --check`.
- Client-side advisory validation (CRLF, shebang, heuristic checks).
- Script execution with timeout, output capping (100 KB), and SIGKILL on timeout.
- Four script templates: Bash basic, Bash Termux notify, Python CLI, Node CLI.
- Template picker modal in the web UI.
- Find/replace bar in the editor.
- Font size control.
- Responsive layout with sidebar, editor, output drawer, and status bar.
- Dark/light mode toggle.
- Service worker for offline-first app shell caching.
- PWA manifest for installability.
- CLI subcommands: `serve`, `stop`, `new`, `edit`, `list`, `save`, `validate`,
  `run`, `export`, `backups`, `doctor`.
- Export to `/sdcard/Download` or `$PREFIX/bin` with shebang rewrite.
- `doctor` command to check environment health.
- Idempotent `install.sh` and `uninstall.sh` for Termux.
- Termux:Widget shortcut support.
- GitHub Actions workflows: CI, GitHub Pages deployment, release.
- Comprehensive test suite (unittest, no external test dependencies).
- Security headers: CSP, `X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy`.
- Host/Origin header validation to prevent DNS rebinding attacks.
- Path traversal protection in all file operations.
- 0600 permissions on server state files.
- Log redaction for query strings containing tokens.
- Wake-lock management via `termux-wake-lock` / `termux-wake-unlock`.

[Unreleased]: https://github.com/K1LLLAGT/script-editor/compare/v0.1.3...HEAD
[0.1.3]: https://github.com/K1LLLAGT/script-editor/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/K1LLLAGT/script-editor/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/K1LLLAGT/script-editor/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/K1LLLAGT/script-editor/releases/tag/v0.1.0
