"""CLI entry point for script-editor."""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

from script_editor.config import (
    SCRIPT_EDITOR_HOME, SCRIPTS_DIR, BACKUPS_DIR, DEFAULT_HOST, DEFAULT_PORT,
    PREFIX_BIN, EXPORT_SDCARD_DIR, read_version,
)
from script_editor import opener, storage, validator
from script_editor import templates as tmpl


def _serve(args):
    from script_editor.server import ScriptEditorServer
    # Check for existing healthy server
    state, state_file = opener.find_running_server(SCRIPT_EDITOR_HOME)
    if state and not getattr(args, "new_instance", False):
        host = state.get("host", DEFAULT_HOST)
        port = state.get("port", DEFAULT_PORT)
        base_url = f"http://{host}:{port}"
        print(f"Reusing existing server at {base_url}", flush=True)
        # Mint a new launch code
        try:
            req = urllib.request.Request(
                f"{base_url}/api/launch-code",
                data=b"{}",
                headers={
                    "X-Script-Editor-Token": state["token"],
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as r:
                data = json.loads(r.read())
                open_url = data.get("url", base_url)
        except Exception:
            open_url = base_url
        print(f"Open: {open_url}", flush=True)
        if opener.should_auto_open(
            getattr(args, "open", False),
            getattr(args, "no_open", False),
        ):
            opened, method = opener.open_in_browser(open_url)
            if opened:
                print(f"Opened via {method}")
        return 0

    host = getattr(args, "host", DEFAULT_HOST) or DEFAULT_HOST
    port = getattr(args, "port", DEFAULT_PORT) or DEFAULT_PORT
    lan = getattr(args, "lan", False)
    no_wakelock = getattr(args, "no_wakelock", False)
    new_instance = getattr(args, "new_instance", False)
    allow_origins = getattr(args, "allow_origin", None)

    if host != "127.0.0.1" and host != "localhost" and not lan:
        print(f"Error: --host {host} requires --lan", file=sys.stderr)
        return 1

    state_file = SCRIPT_EDITOR_HOME / "server.json"
    if new_instance:
        import secrets
        rand_port = port + int(secrets.token_hex(2), 16) % 1000 + 1
        state_file = SCRIPT_EDITOR_HOME / f"server-{rand_port}.json"

    srv = ScriptEditorServer(
        host=host, port=port, lan=lan,
        allow_origins=[allow_origins] if allow_origins else [],
        no_wakelock=no_wakelock,
        state_file=state_file,
    )
    # Mint a launch code for browser opening
    srv.start()
    code = srv.mint_launch_code()
    base_url = f"http://{srv.host}:{srv.port}"
    open_url = f"{base_url}/open?code={code}"
    print(f"Script Editor running at {base_url}", flush=True)
    print(f"Open: {open_url}", flush=True)

    if opener.should_auto_open(
        getattr(args, "open", False),
        getattr(args, "no_open", False),
    ):
        if opener.wait_for_server(base_url, timeout=5.0):
            opened, method = opener.open_in_browser(open_url)
            if opened:
                print(f"Opened via {method}")
        else:
            print("Server did not start in time")

    try:
        srv._thread.join()
    except KeyboardInterrupt:
        srv.stop()
    return 0


def _stop(args):
    all_instances = getattr(args, "all", False)
    home = SCRIPT_EDITOR_HOME
    stopped = 0
    for state_file in home.glob("server*.json"):
        state = opener.read_server_state(state_file)
        if not state:
            continue
        host = state.get("host", DEFAULT_HOST)
        port = state.get("port", DEFAULT_PORT)
        token = state.get("token", "")
        base_url = f"http://{host}:{port}"
        # Confirm PID via /api/session
        confirmed_pid = None
        try:
            req = urllib.request.Request(
                f"{base_url}/api/session",
                headers={"X-Script-Editor-Token": token},
            )
            with urllib.request.urlopen(req, timeout=3) as r:
                session = json.loads(r.read())
                confirmed_pid = session.get("pid")
        except Exception:
            pass
        # Try graceful shutdown
        shutdown_ok = False
        if confirmed_pid:
            try:
                req = urllib.request.Request(
                    f"{base_url}/api/shutdown",
                    data=b"{}",
                    headers={
                        "X-Script-Editor-Token": token,
                        "Content-Type": "application/json",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=3) as r:
                    shutdown_ok = True
                    print(f"Stopped server on port {port}")
                    stopped += 1
            except Exception:
                pass
        # Send SIGTERM only if session confirmed PID and shutdown failed
        if not shutdown_ok and confirmed_pid:
            import signal
            try:
                os.kill(confirmed_pid, signal.SIGTERM)
                print(f"Sent SIGTERM to pid {confirmed_pid} (port {port})")
                stopped += 1
                # Wait briefly for cleanup
                for _ in range(10):
                    time.sleep(0.3)
                    try:
                        os.kill(confirmed_pid, 0)
                    except ProcessLookupError:
                        break
            except ProcessLookupError:
                pass
        opener.clear_server_state(state_file)
        if not all_instances:
            break
    if stopped == 0:
        print("No running Script Editor server found")
    return 0


def _new(args):
    name = args.name
    template_id = getattr(args, "template", None)
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        storage._resolve_safe(SCRIPTS_DIR, name)
    except PermissionError:
        print(f"Error: invalid path '{name}'", file=sys.stderr)
        return 1
    path = SCRIPTS_DIR / name
    if path.exists():
        print(f"Error: {name} already exists", file=sys.stderr)
        return 1
    content = ""
    if template_id:
        t = tmpl.get_template(template_id)
        if t:
            content = t["content"]
        else:
            print(f"Template '{template_id}' not found", file=sys.stderr)
            return 1
    storage.atomic_save(path, content)
    print(f"Created {path}")
    return 0


def _edit(args):
    name = args.name
    path = SCRIPTS_DIR / name
    if not path.exists():
        print(f"Error: {name} not found", file=sys.stderr)
        return 1
    editor = os.environ.get("EDITOR") or shutil.which("nano") or shutil.which("vi") or "vi"
    result = subprocess.run([editor, str(path)])
    return result.returncode


def _list(args):
    if not SCRIPTS_DIR.exists():
        print("No scripts directory found")
        return 0
    scripts = sorted(SCRIPTS_DIR.iterdir())
    if not scripts:
        print("No scripts found")
        return 0
    for p in scripts:
        if p.is_file():
            st = p.stat()
            x = "x" if (st.st_mode & 0o111) else "-"
            print(f"[{x}] {p.name}  ({st.st_size} bytes)")
    return 0


def _save(args):
    src = pathlib.Path(args.src)
    dest = getattr(args, "dest", None) or src.name
    make_exec = getattr(args, "exec", False)
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    content = src.read_text(encoding="utf-8")
    storage.save_script(SCRIPTS_DIR, BACKUPS_DIR, dest, content, make_exec=make_exec)
    print(f"Saved {dest}")
    return 0


def _validate(args):
    name = args.name
    path = SCRIPTS_DIR / name
    if not path.exists():
        print(f"Error: {name} not found", file=sys.stderr)
        return 1
    result = validator.validate(path)
    if result["ok"]:
        print(f"OK ({result.get('language', 'unknown')})")
    else:
        print(f"FAIL ({result.get('language', 'unknown')})")
    for severity, msg in result.get("issues", []):
        print(f"  [{severity.upper()}] {msg}")
    return 0 if result["ok"] else 1


def _run(args):
    name = args.name
    path = SCRIPTS_DIR / name
    if not path.exists():
        print(f"Error: {name} not found", file=sys.stderr)
        return 1
    from script_editor.runner import run_cli
    return run_cli(str(path), yes=getattr(args, "yes", False), run_args=getattr(args, "run_args", None))


def _export(args):
    name = args.name
    force = getattr(args, "force", False)
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    if getattr(args, "sdcard", False):
        try:
            dst = storage.export_sdcard(SCRIPTS_DIR, name, EXPORT_SDCARD_DIR, force=force)
            print(f"Exported to {dst}")
            print("Note: files on /sdcard cannot be made executable (FAT/exFAT filesystem)")
        except FileExistsError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except PermissionError:
            print("Error: cannot write to /sdcard — run termux-setup-storage first", file=sys.stderr)
            return 1
    elif getattr(args, "bin", False):
        try:
            dst = storage.export_bin(SCRIPTS_DIR, name, PREFIX_BIN, force=force)
            print(f"Installed to {dst}")
        except FileNotFoundError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except FileExistsError as e:
            print(f"Error: {e} (use --force to overwrite)", file=sys.stderr)
            return 1
    return 0


def _backups(args):
    name = args.name
    restore = getattr(args, "restore", None)
    if restore:
        try:
            storage.restore_backup(SCRIPTS_DIR, BACKUPS_DIR, name, restore)
            print(f"Restored {restore} -> {name}")
        except FileNotFoundError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    else:
        backups = storage.list_backups(BACKUPS_DIR, name)
        if not backups:
            print(f"No backups for {name}")
        for b in backups:
            print(b)
    return 0


def _doctor(args):
    checks = []

    def check(name, cmd_or_fn, optional=False):
        if callable(cmd_or_fn):
            try:
                ok, msg = cmd_or_fn()
            except Exception as e:
                ok, msg = False, str(e)
        else:
            ok = bool(shutil.which(cmd_or_fn))
            msg = "found" if ok else "not found"
        status = "PASS" if ok else ("WARN" if optional else "FAIL")
        checks.append((status, name, msg))

    check("python3", "python3")
    check("bash", "bash")
    check("termux-open-url", "termux-open-url", optional=True)
    check("am (Android activity manager)", "am", optional=True)
    check("termux-wake-lock", "termux-wake-lock", optional=True)
    check("termux-wake-unlock", "termux-wake-unlock", optional=True)
    check("node (optional)", "node", optional=True)
    check("shellcheck (optional)", "shellcheck", optional=True)

    def check_sdcard():
        sdcard = pathlib.Path("/sdcard")
        if not sdcard.exists():
            return False, "/sdcard not found (run termux-setup-storage)"
        try:
            test = sdcard / ".script-editor-test"
            test.write_text("test")
            test.unlink()
            return True, "writable"
        except Exception as e:
            return False, str(e)

    check("/sdcard write access", check_sdcard, optional=True)

    prefix_bin = PREFIX_BIN
    checks.append(("PASS" if prefix_bin.exists() else "WARN", "$PREFIX/bin", str(prefix_bin)))

    any_fail = False
    for status, name, msg in checks:
        print(f"[{status:4s}] {name}: {msg}")
        if status == "FAIL":
            any_fail = True
    return 1 if any_fail else 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="script-editor",
        description="Termux-native script editor with web UI",
    )
    parser.add_argument("--version", action="store_true", help="Show version and exit")

    # Serve flags at top level (work with no subcommand)
    _add_serve_args(parser)

    sub = parser.add_subparsers(dest="subcommand")

    # serve
    serve_p = sub.add_parser("serve", help="Start the web UI server")
    _add_serve_args(serve_p)

    # stop
    stop_p = sub.add_parser("stop", help="Stop the server")
    stop_p.add_argument("--all", action="store_true", help="Stop all instances")

    # new
    new_p = sub.add_parser("new", help="Create a new script")
    new_p.add_argument("name")
    new_p.add_argument("--template", help="Template ID")

    # edit
    edit_p = sub.add_parser("edit", help="Open script in $EDITOR")
    edit_p.add_argument("name")

    # list
    sub.add_parser("list", help="List scripts")

    # save
    save_p = sub.add_parser("save", help="Save a file as a script")
    save_p.add_argument("src")
    save_p.add_argument("dest", nargs="?")
    save_p.add_argument("--exec", action="store_true", help="Make executable")

    # validate
    val_p = sub.add_parser("validate", help="Validate a script")
    val_p.add_argument("name")

    # run
    run_p = sub.add_parser("run", help="Run a script")
    run_p.add_argument("name")
    run_p.add_argument("--yes", "-y", action="store_true", help="Skip confirmation")
    run_p.add_argument(
        "--run-args", nargs="*", default=None, dest="run_args", metavar="ARG",
        help="Arguments to pass to the script",
    )

    # export
    exp_p = sub.add_parser("export", help="Export a script")
    exp_p.add_argument("name")
    exp_p.add_argument("--sdcard", action="store_true")
    exp_p.add_argument("--bin", action="store_true")
    exp_p.add_argument("--force", action="store_true")

    # backups
    bak_p = sub.add_parser("backups", help="Manage backups")
    bak_p.add_argument("name")
    bak_p.add_argument("--restore", metavar="ID")

    # doctor
    sub.add_parser("doctor", help="Check environment")

    return parser


def _add_serve_args(p):
    p.add_argument("--host", default=None)
    p.add_argument("--port", type=int, default=None)
    p.add_argument("--lan", action="store_true")
    p.add_argument("--allow-origin", default=None)
    p.add_argument("--open", action="store_true")
    p.add_argument("--no-open", action="store_true")
    p.add_argument("--no-wakelock", action="store_true")
    p.add_argument("--new-instance", action="store_true")


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.version:
        print(read_version())
        return 0

    cmd = args.subcommand
    if cmd is None or cmd == "serve":
        return _serve(args)
    elif cmd == "stop":
        return _stop(args)
    elif cmd == "new":
        return _new(args)
    elif cmd == "edit":
        return _edit(args)
    elif cmd == "list":
        return _list(args)
    elif cmd == "save":
        return _save(args)
    elif cmd == "validate":
        return _validate(args)
    elif cmd == "run":
        return _run(args)
    elif cmd == "export":
        return _export(args)
    elif cmd == "backups":
        return _backups(args)
    elif cmd == "doctor":
        return _doctor(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
