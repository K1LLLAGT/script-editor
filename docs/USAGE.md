# Usage Guide

## Starting the Server

```bash
script-editor
```

The server starts on `http://127.0.0.1:8765` (or the next free port) and
opens your browser automatically.

```bash
script-editor serve --port 9000 --no-open
```

Flags:

| Flag | Description |
|------|-------------|
| `--port PORT` | Listen port (default 8765) |
| `--host HOST` | Bind address (default 127.0.0.1) |
| `--lan` | Bind to 0.0.0.0 for LAN access |
| `--open` | Force open browser even in CI/SSH |
| `--no-open` | Never open browser |
| `--no-wakelock` | Skip termux-wake-lock |
| `--new-instance` | Start a second instance alongside an existing one |

## Web UI

### File List (Sidebar)
- Click a file to open it in the editor.
- `+ New Script` creates a new file (with optional template).
- `Open Local File` opens a file from your device (standalone or termux mode).
- Refresh button reloads the file list.

### Editor
- Full-height monospace editor with line numbers.
- **Tab** inserts 4 spaces.
- **Ctrl+S** saves the current file.
- **Ctrl+F** opens the find/replace bar.
- Font size controls in the toolbar.

### Toolbar Actions
- **Save** — save the current file to the server.
- **Run** — save then execute the script (requires confirmation).
- **Validate** — check syntax server-side (Termux) or client-side (standalone).
- **Template** — open the template picker to insert a starter script.
- **Find** — toggle the find/replace bar.
- **Delete** — delete the script (a backup is made first).
- **Save local** — download the editor content as a file.

### Output Drawer
Appears below the editor after running a script. Shows stdout and stderr
separately. Output is capped at 100 KB; longer output is truncated.

### Status Bar
Shows language, line endings (LF/CRLF), line count, and current mode.

## CLI Subcommands

### new
```bash
script-editor new myscript.sh
script-editor new myapp.py --template python_cli
```

### edit
```bash
script-editor edit myscript.sh
```
Opens the script in `$EDITOR` (falls back to `nano` or `vi`).

### list
```bash
script-editor list
```

### validate
```bash
script-editor validate myscript.sh
```
Exits 0 if no errors, 1 otherwise.

### run
```bash
script-editor run myscript.sh
script-editor run myscript.sh --yes  # skip confirmation
```

### export
```bash
# Copy to /sdcard/Download/script-editor/
script-editor export myscript.sh --sdcard

# Install to $PREFIX/bin/myscript with shebang rewrite
script-editor export myscript.sh --bin
script-editor export myscript.sh --bin --force  # overwrite existing
```

### backups
```bash
# List backups
script-editor backups myscript.sh

# Restore a backup
script-editor backups myscript.sh --restore myscript.20260101T000000Z.sh
```

### stop
```bash
script-editor stop           # stop the primary instance
script-editor stop --all     # stop all instances
```

### doctor
```bash
script-editor doctor
```
Checks for required and optional tools, sdcard access, and `$PREFIX/bin`.

## Templates

Templates are in `templates/`:

| ID | File | Language |
|----|------|----------|
| `bash_basic` | `bash_basic.sh` | Bash |
| `bash_termux_notify` | `bash_termux_notify.sh` | Bash |
| `python_cli` | `python_cli.py` | Python |
| `node_cli` | `node_cli.js` | JavaScript |

## Environment Variables

| Variable | Purpose |
|----------|---------|
| `SCRIPT_EDITOR_HOME` | Override `~/.script-editor` |
| `SCRIPT_EDITOR_NO_OPEN` | Set to `1` to suppress browser opening |
| `SCRIPT_EDITOR_DATA` | Override package data directory |
| `PREFIX` | Termux prefix (default `/usr`) |
| `EDITOR` | Editor for `script-editor edit` |
