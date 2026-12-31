"""Script runner with confirmation, timeout, and output capping."""
import os
import pathlib
import signal
import subprocess
import sys
import threading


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


def run_cli(script_path, confirmed=False, yes=False, run_args=None):
    """Run script in CLI mode: pass-through stdin/stdout/stderr, return exit code."""
    if not confirmed and not yes:
        answer = input(f"Run {script_path}? [y/N] ").strip().lower()
        if answer != "y":
            print("Cancelled.")
            return 1
    interp = _detect_interpreter(script_path)
    cmd = interp + [str(script_path)] + list(run_args or [])
    result = subprocess.run(cmd)
    return result.returncode


def _drain_pipe(pipe, buf, limit, capped_flag):
    """Read from pipe into buf, capping appends at limit bytes but draining until EOF.

    capped_flag is a list used as a mutable boolean: capped_flag[0] is set to True
    if any data was discarded because the buffer hit the limit.
    """
    chunk_size = 8192
    while True:
        chunk = pipe.read(chunk_size)
        if not chunk:
            break
        remaining = limit - len(buf)
        if remaining > 0:
            buf.extend(chunk[:remaining])
        if len(chunk) > remaining:
            capped_flag[0] = True  # data discarded


def run_web(script_path, timeout=30, args=None):
    """Run script for web UI: capture output, enforce timeout, kill on timeout."""
    interp = _detect_interpreter(script_path)
    cmd = interp + [str(script_path)] + list(args or [])
    truncated = False

    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        )

        stdout_buf = bytearray()
        stderr_buf = bytearray()
        half = MAX_OUTPUT // 2
        stdout_capped = [False]
        stderr_capped = [False]

        t_out = threading.Thread(
            target=_drain_pipe, args=(proc.stdout, stdout_buf, half, stdout_capped), daemon=True
        )
        t_err = threading.Thread(
            target=_drain_pipe, args=(proc.stderr, stderr_buf, half, stderr_capped), daemon=True
        )
        t_out.start()
        t_err.start()

        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except OSError:
                proc.kill()
            proc.wait()
            truncated = True

        t_out.join(timeout=5)
        t_err.join(timeout=5)

        returncode = proc.returncode
    except Exception as e:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": str(e), "truncated": False}

    if stdout_capped[0] or stderr_capped[0] or len(stdout_buf) + len(stderr_buf) > MAX_OUTPUT:
        truncated = True

    stdout_text = stdout_buf.decode("utf-8", errors="replace")
    stderr_text = stderr_buf.decode("utf-8", errors="replace")

    return {
        "ok": returncode == 0,
        "returncode": returncode,
        "stdout": stdout_text,
        "stderr": stderr_text,
        "truncated": truncated,
    }
