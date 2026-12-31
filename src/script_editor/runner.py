"""Script runner with confirmation, timeout, and output capping."""
import os
import pathlib
import signal
import subprocess
import sys


MAX_OUTPUT = 100 * 1024  # 100 KB


def _detect_interpreter(path):
    path = pathlib.Path(path)
    ext = path.suffix.lower()
    content = ""
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        pass
    first = content.splitlines()[0] if content.strip() else ""
    if first.startswith("#!"):
        # Use the shebang interpreter
        shebang = first[2:].strip().split()
        if shebang:
            return shebang
    if ext == ".py":
        return [sys.executable]
    if ext in (".js", ".mjs"):
        return ["node"]
    if ext in (".sh", ".bash"):
        return ["bash"]
    return ["bash"]


def run_cli(script_path, confirmed=False, yes=False):
    """Run script in CLI mode: pass-through stdin/stdout/stderr, return exit code."""
    if not confirmed and not yes:
        answer = input(f"Run {script_path}? [y/N] ").strip().lower()
        if answer != "y":
            print("Cancelled.")
            return 1
    interp = _detect_interpreter(script_path)
    cmd = interp + [str(script_path)]
    result = subprocess.run(cmd)
    return result.returncode


def run_web(script_path, timeout=30):
    """Run script for web UI: capture output, enforce timeout, kill on timeout."""
    interp = _detect_interpreter(script_path)
    cmd = interp + [str(script_path)]
    truncated = False

    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            stdout, stderr = proc.communicate()
            truncated = True
        returncode = proc.returncode
    except Exception as e:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": str(e), "truncated": False}

    stdout_text = stdout.decode("utf-8", errors="replace")
    stderr_text = stderr.decode("utf-8", errors="replace")

    combined_len = len(stdout_text) + len(stderr_text)
    if combined_len > MAX_OUTPUT:
        stdout_text = stdout_text[:MAX_OUTPUT // 2]
        stderr_text = stderr_text[:MAX_OUTPUT // 2]
        truncated = True

    return {
        "ok": returncode == 0,
        "returncode": returncode,
        "stdout": stdout_text,
        "stderr": stderr_text,
        "truncated": truncated,
    }
