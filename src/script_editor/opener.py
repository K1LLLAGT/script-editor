import json
import os
import pathlib
import platform
import subprocess
import time
import urllib.request
import urllib.error
import secrets
import stat
import webbrowser as _webbrowser
from datetime import datetime, timezone


def should_auto_open(open_flag=False, no_open_flag=False, env=None):
    if env is None:
        env = os.environ
    if no_open_flag or env.get("SCRIPT_EDITOR_NO_OPEN", "").lower() in ("1", "true", "yes"):
        return False
    if open_flag:
        return True
    if env.get("CI") or env.get("SSH_CONNECTION") or env.get("SSH_TTY"):
        return False
    return True


def wait_for_server(base_url, timeout=5.0):
    url = base_url.rstrip("/") + "/api/health"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as r:
                data = json.loads(r.read())
                if data.get("app") == "script-editor":
                    return True
        except Exception:
            pass
        time.sleep(0.2)
    return False


def open_in_browser(url):
    if not url.startswith(("http://", "https://")):
        return False, "rejected: not http/https"

    # 1. termux-open-url
    try:
        r = subprocess.run(["termux-open-url", url], capture_output=True, timeout=5)
        if r.returncode == 0:
            return True, "termux-open-url"
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass

    # 2. am start (Android activity manager)
    try:
        r = subprocess.run(
            ["am", "start", "-a", "android.intent.action.VIEW", "-d", url],
            capture_output=True, timeout=5
        )
        if r.returncode == 0:
            return True, "am"
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass

    # 3. xdg-open (Linux) or open (macOS)
    if platform.system() == "Darwin":
        opener = "open"
    else:
        opener = "xdg-open"
    try:
        r = subprocess.run([opener, url], capture_output=True, timeout=5)
        if r.returncode == 0:
            return True, opener
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass

    # 4. webbrowser module
    try:
        ok = _webbrowser.open(url, new=2)
        return ok, "webbrowser"
    except Exception:
        return False, "all-failed"


def write_server_state(state_file, data):
    state_file = pathlib.Path(state_file)
    state_file.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(state_file), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    try:
        os.write(fd, json.dumps(data).encode())
    finally:
        os.close(fd)


def read_server_state(state_file):
    try:
        return json.loads(pathlib.Path(state_file).read_text())
    except Exception:
        return None


def clear_server_state(state_file):
    try:
        pathlib.Path(state_file).unlink()
    except Exception:
        pass


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def find_running_server(home_dir):
    home_dir = pathlib.Path(home_dir)
    for state_file in home_dir.glob("server*.json"):
        state = read_server_state(state_file)
        if not state:
            clear_server_state(state_file)
            continue
        pid = state.get("pid")
        if not pid or not _pid_alive(pid):
            clear_server_state(state_file)
            continue
        host = state.get("host", "127.0.0.1")
        port = state.get("port", 8765)
        base_url = f"http://{host}:{port}"
        # Check health
        try:
            with urllib.request.urlopen(f"{base_url}/api/health", timeout=2.0) as r:
                health = json.loads(r.read())
                if health.get("app") != "script-editor":
                    clear_server_state(state_file)
                    continue
        except Exception:
            clear_server_state(state_file)
            continue
        # Check session PID matches
        token = state.get("token", "")
        try:
            req = urllib.request.Request(
                f"{base_url}/api/session",
                headers={"X-Script-Editor-Token": token}
            )
            with urllib.request.urlopen(req, timeout=2.0) as r:
                session = json.loads(r.read())
                if session.get("pid") != pid:
                    clear_server_state(state_file)
                    continue
        except Exception:
            clear_server_state(state_file)
            continue
        return state, state_file
    return None, None


def acquire_wake_lock():
    try:
        subprocess.run(["termux-wake-lock"], capture_output=True, timeout=5)
    except Exception:
        pass


def release_wake_lock():
    try:
        subprocess.run(["termux-wake-unlock"], capture_output=True, timeout=5)
    except Exception:
        pass
