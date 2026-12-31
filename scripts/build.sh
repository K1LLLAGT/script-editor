#!/usr/bin/env bash
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export REPO_ROOT
VERSION="$(cat "$REPO_ROOT/VERSION")"
DIST="$REPO_ROOT/dist"

echo "=== Script Editor Build v$VERSION ==="

# 1. Clean dist/
rm -rf "$DIST"
mkdir -p "$DIST"

# 2. Generate templates.json
echo "Generating templates.json..."
python3 - <<PYEOF
import json, pathlib, os

REPO = pathlib.Path(os.environ['REPO_ROOT'])
TEMPLATES_DIR = REPO / 'templates'
METADATA = {
    'bash_basic.sh': {
        'id': 'bash_basic',
        'name': 'Bash Basic',
        'description': 'Bash script with set -euo pipefail, argument parsing, and help flag',
        'language': 'bash',
    },
    'bash_termux_notify.sh': {
        'id': 'bash_termux_notify',
        'name': 'Bash Termux Notify',
        'description': 'Bash script using termux-notification/termux-toast with fallback',
        'language': 'bash',
    },
    'python_cli.py': {
        'id': 'python_cli',
        'name': 'Python CLI',
        'description': 'Python CLI script with argparse, main(), and exit codes',
        'language': 'python',
    },
    'node_cli.js': {
        'id': 'node_cli',
        'name': 'Node CLI',
        'description': 'Minimal Node.js CLI starter',
        'language': 'javascript',
    },
}

templates = []
for filename, meta in METADATA.items():
    path = TEMPLATES_DIR / filename
    content = path.read_text(encoding='utf-8') if path.exists() else ''
    templates.append({**meta, 'filename': filename, 'content': content})

out = REPO / 'dist' / 'templates.json'
out.write_text(json.dumps({'templates': templates}, indent=2))
print(f'  Written: {out}')
PYEOF

# 3. Build dist/web/
echo "Building dist/web/..."
WEB_SRC="$REPO_ROOT/src/script_editor/web"
WEB_DST="$DIST/web"
mkdir -p "$WEB_DST"

cp "$WEB_SRC"/*.html "$WEB_DST/"
cp "$WEB_SRC"/*.js "$WEB_DST/"
cp "$WEB_SRC"/*.css "$WEB_DST/"
cp "$WEB_SRC"/*.svg "$WEB_DST/"
cp "$WEB_SRC"/*.webmanifest "$WEB_DST/"
cp "$DIST/templates.json" "$WEB_DST/"
cp "$REPO_ROOT/VERSION" "$WEB_DST/"
# Inject version into sw.js (replace __APP_VERSION__ placeholder)
sed -i "s/__APP_VERSION__/$VERSION/g" "$WEB_DST/sw.js"
touch "$WEB_DST/.nojekyll"

echo "  dist/web/ contains:"
ls "$WEB_DST"

# 4. Build tar.gz
echo "Building dist/script-editor-$VERSION.tar.gz..."
python3 - <<PYEOF2
import tarfile, pathlib, os

REPO = pathlib.Path(os.environ['REPO_ROOT'])
VERSION = open(REPO / 'VERSION').read().strip()
DIST = REPO / 'dist'
archive_name = f'script-editor-{VERSION}'
out = DIST / f'{archive_name}.tar.gz'

INCLUDE_DIRS = ['src', 'templates', 'scripts', 'termux', 'tests', 'docs', '.github']
INCLUDE_FILES = [
    'VERSION', 'LICENSE', 'README.md', 'CHANGELOG.md', 'CLAUDE.md',
    'CONTRIBUTING.md', 'CODE_OF_CONDUCT.md', 'SECURITY.md',
    '.editorconfig', '.gitignore', '.gitattributes',
]

def should_include(path):
    rel = path.relative_to(REPO)
    parts = rel.parts
    if parts[0] == 'dist' or parts[0] == '.git':
        return False
    if path.is_file() and path.suffix == '.pyc':
        return False
    if '__pycache__' in parts:
        return False
    return True

with tarfile.open(out, 'w:gz') as tar:
    for f in INCLUDE_FILES:
        p = REPO / f
        if p.exists():
            tar.add(p, arcname=f'{archive_name}/{f}')
    for d in INCLUDE_DIRS:
        p = REPO / d
        if p.exists():
            for item in sorted(p.rglob('*')):
                if should_include(item):
                    tar.add(item, arcname=f'{archive_name}/{item.relative_to(REPO)}')

print(f'  Written: {out}')
PYEOF2

# 5. Build zip
echo "Building dist/script-editor-$VERSION.zip..."
python3 - <<PYEOF3
import zipfile, pathlib, os

REPO = pathlib.Path(os.environ['REPO_ROOT'])
VERSION = open(REPO / 'VERSION').read().strip()
DIST = REPO / 'dist'
archive_name = f'script-editor-{VERSION}'
out = DIST / f'{archive_name}.zip'

INCLUDE_FILES = [
    'VERSION', 'LICENSE', 'README.md', 'CHANGELOG.md', 'CLAUDE.md',
    'CONTRIBUTING.md', 'CODE_OF_CONDUCT.md', 'SECURITY.md',
    '.editorconfig', '.gitignore', '.gitattributes',
]
INCLUDE_DIRS = ['src', 'templates', 'scripts', 'termux', 'tests', 'docs', '.github']

def should_include(path):
    rel = path.relative_to(REPO)
    parts = rel.parts
    if parts[0] == 'dist' or parts[0] == '.git':
        return False
    if path.is_file() and path.suffix == '.pyc':
        return False
    if '__pycache__' in parts:
        return False
    return True

with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zf:
    for f in INCLUDE_FILES:
        p = REPO / f
        if p.exists():
            zf.write(p, f'{archive_name}/{f}')
    for d in INCLUDE_DIRS:
        p = REPO / d
        if p.exists():
            for item in sorted(p.rglob('*')):
                if should_include(item) and item.is_file():
                    zf.write(item, f'{archive_name}/{item.relative_to(REPO)}')

print(f'  Written: {out}')
PYEOF3

# 6. SHA256SUMS
echo "Generating SHA256SUMS.txt..."
python3 - <<PYEOF4
import hashlib, pathlib, os

REPO = pathlib.Path(os.environ['REPO_ROOT'])
VERSION = open(REPO / 'VERSION').read().strip()
DIST = REPO / 'dist'

files = [
    DIST / f'script-editor-{VERSION}.tar.gz',
    DIST / f'script-editor-{VERSION}.zip',
]

lines = []
for f in files:
    if f.exists():
        h = hashlib.sha256(f.read_bytes()).hexdigest()
        lines.append(f'{h}  {f.name}')

(DIST / 'SHA256SUMS.txt').write_text('\n'.join(lines) + '\n')
print(f'  Written: {DIST}/SHA256SUMS.txt')
PYEOF4

# 7. Verify: extract archive and test
echo "Verifying build..."
TMPDIR_VERIFY="$(mktemp -d)"
export TMPDIR_VERIFY
trap 'rm -rf "$TMPDIR_VERIFY"' EXIT

python3 - <<PYEOF5
import tarfile, pathlib, os

REPO = pathlib.Path(os.environ['REPO_ROOT'])
VERSION = open(REPO / 'VERSION').read().strip()
DIST = REPO / 'dist'
tmpdir = pathlib.Path(os.environ['TMPDIR_VERIFY'])

tgz = DIST / f'script-editor-{VERSION}.tar.gz'
with tarfile.open(tgz) as tar:
    tar.extractall(tmpdir)

extracted = tmpdir / f'script-editor-{VERSION}'
assert extracted.exists(), f'Extracted dir not found: {extracted}'
assert (extracted / 'VERSION').exists(), 'VERSION missing from archive'
assert (extracted / 'src' / 'script_editor' / '__init__.py').exists(), '__init__.py missing'
print(f'  Archive extraction OK: {extracted}')
PYEOF5

EXTRACT_DIR="$TMPDIR_VERIFY/script-editor-$VERSION"
PYTHONPATH="$EXTRACT_DIR/src" python3 -m script_editor --version
PYTHONPATH="$EXTRACT_DIR/src" python3 -m script_editor --help > /dev/null

# Verify web
[[ -f "$DIST/web/index.html" ]] || { echo "ERROR: dist/web/index.html missing"; exit 1; }
[[ -f "$DIST/web/templates.json" ]] || { echo "ERROR: dist/web/templates.json missing"; exit 1; }
python3 -m json.tool "$DIST/web/templates.json" > /dev/null
pass_count=$(python3 -c "
import json
with open('$DIST/web/templates.json') as f:
    data = json.load(f)
print(len(data.get('templates', [])))
")
echo "  templates.json: $pass_count templates"

echo ""
echo "=== Build complete: dist/ ==="
ls -lh "$DIST"
