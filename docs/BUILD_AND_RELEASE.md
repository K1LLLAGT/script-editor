# Build and Release

## Build

```bash
./scripts/build.sh
```

The build script:

1. Reads `VERSION`.
2. Cleans `dist/`.
3. Generates `dist/templates.json` from `templates/`.
4. Copies web assets to `dist/web/` and adds `templates.json`, `VERSION`,
   `.nojekyll`.
5. Builds `dist/script-editor-VERSION.tar.gz`.
6. Builds `dist/script-editor-VERSION.zip`.
7. Generates `dist/SHA256SUMS.txt`.
8. Verifies: extracts the archive, runs `--version` and `--help`, checks
   `dist/web/index.html` and `dist/web/templates.json`.

## Lint

```bash
./scripts/lint.sh
```

Checks:
- `bash -n` on all `.sh` files
- Python `compile()` on all `.py` files (no `.pyc` written)
- `node --check` on `.js` files (if node is available)
- JSON validity of `manifest.webmanifest` and `dist/templates.json`
- No CRLF line endings in source files
- Executable bit on `scripts/*.sh` and `termux/*.sh`
- No external URLs in `src/script_editor/web/` files
- No root-relative paths in web files
- No hardcoded `/data/data/com.termux` paths
- shellcheck (optional, skipped if not installed)
- ruff (optional, skipped if not installed)

## Test

```bash
./scripts/test.sh
```

Runs all `unittest` tests in `tests/`. No external test dependencies.

## Release Process

1. Update `VERSION` with the new version number.
2. Add a `[VERSION]` entry to `CHANGELOG.md`.
3. Run `./scripts/release.sh` — this checks for a clean tree, validates the
   CHANGELOG entry, runs lint/test/build.
4. Commit: `git commit -am "Release v0.x.y"`
5. Tag: `git tag -a v0.x.y -m "Release v0.x.y"`
6. Push: `git push origin main && git push origin v0.x.y`

The `release.yml` GitHub Actions workflow fires on the tag push, runs
lint/test/build, and creates a GitHub Release with the archives and checksums.

## GitHub Pages

The `pages.yml` workflow deploys `dist/web/` to GitHub Pages on every push to
`main`. The `.nojekyll` file prevents Jekyll processing. All asset paths in
`dist/web/` are relative, so the app works at any sub-path.

## archives

The archives (`tar.gz` and `zip`) include:
- `src/` — Python package
- `templates/` — script templates
- `scripts/` — build/dev/lint/test scripts
- `termux/` — install/uninstall/launcher scripts
- `tests/` — test suite
- `docs/` — documentation
- `.github/` — workflows and issue templates
- Root files: `VERSION`, `LICENSE`, `README.md`, `CHANGELOG.md`, etc.

The archives do NOT include `dist/`, `.git/`, `__pycache__/`, or `.pyc` files.
