# Termux Setup

## Requirements

Install these packages in Termux:

```bash
pkg update && pkg upgrade
pkg install python git bash
```

Optional but recommended:

```bash
pkg install nodejs   # JavaScript syntax validation
pkg install nano     # editor for `script-editor edit`
```

## Storage Access (for /sdcard export)

To export scripts to your Downloads folder:

```bash
termux-setup-storage
```

Then restart Termux. After this, `/sdcard` will be accessible and
`script-editor export <script> --sdcard` will work.

## Install

```bash
git clone https://github.com/K1LLLAGT/script-editor.git
cd script-editor
bash termux/install.sh
```

This:
1. Copies the package to `~/.local/share/script-editor/`.
2. Installs a launcher to `$PREFIX/bin/script-editor`.
3. Rewrites the launcher shebang to the absolute bash path.
4. Creates `~/.script-editor/{scripts,backups}/`.
5. Runs `script-editor doctor` to verify the environment.

For development (editable install, uses repo directly):

```bash
bash termux/install.sh --editable
```

## Uninstall

```bash
bash termux/uninstall.sh
# or with --purge to also delete ~/.script-editor/
bash termux/uninstall.sh --purge
```

## Termux:Widget Shortcut

To add a home screen widget that launches Script Editor:

```bash
mkdir -p ~/.shortcuts
cp termux/shortcut.sh ~/.shortcuts/Script\ Editor.sh
chmod +x ~/.shortcuts/Script\ Editor.sh
```

Then long-press on your home screen, add a Termux:Widget, and pick
"Script Editor".

## Wake Lock

Script Editor calls `termux-wake-lock` when the server starts to prevent
Android from killing it in the background. This requires the
`com.termux.api` package:

```bash
pkg install termux-api
```

Install the Termux:API companion app from F-Droid and grant the necessary
permissions. If wake lock is not needed, use:

```bash
script-editor serve --no-wakelock
```

## Troubleshooting

**Server not reachable in browser?**
- Check `script-editor doctor`
- Verify the port is not blocked: `ss -tlnp | grep 8765`
- Try `--port 8766` if 8765 is taken

**Browser doesn't open?**
- Run `script-editor serve --no-open` and copy the URL manually.
- Ensure `termux-open-url` is working: `termux-open-url https://example.com`

**Permission denied on /sdcard?**
- Run `termux-setup-storage` and restart Termux.

**python3 not found?**
- `pkg install python`
