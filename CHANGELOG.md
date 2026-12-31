# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Nothing yet.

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

[Unreleased]: https://github.com/K1LLLAGT/script-editor/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/K1LLLAGT/script-editor/releases/tag/v0.1.0
