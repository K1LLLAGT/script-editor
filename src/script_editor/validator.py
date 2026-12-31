"""Syntax validation for bash, python, and javascript."""
import os
import pathlib
import stat
import subprocess
import sys
import tempfile


def _detect_type(path, content=None):
    p = pathlib.Path(path)
    ext = p.suffix.lower()
    if ext in (".sh", ".bash"):
        return "bash"
    if ext == ".py":
        return "python"
    if ext in (".js", ".mjs"):
        return "javascript"
    # Check shebang
    if content is None:
        try:
            content = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return "unknown"
    first = content.splitlines()[0] if content.strip() else ""
    if "python" in first:
        return "python"
    if "node" in first:
        return "javascript"
    if "bash" in first or "sh" in first:
        return "bash"
    return "unknown"


def _check_crlf(content):
    return "\r\n" in content


def _check_shebang(content, lang):
    lines = content.splitlines()
    issues = []
    if not lines:
        return issues
    first = lines[0]
    if not first.startswith("#!"):
        issues.append("missing shebang line")
    elif lang == "bash" and "bash" not in first and "sh" not in first:
        issues.append(f"unusual shebang for bash script: {first}")
    elif lang == "python" and "python" not in first:
        issues.append(f"unusual shebang for python script: {first}")
    elif lang == "javascript" and "node" not in first:
        issues.append(f"unusual shebang for js script: {first}")
    return issues


def validate_bash(content):
    issues = []
    with tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False, encoding="utf-8") as f:
        f.write(content)
        tmp = f.name
    try:
        r = subprocess.run(["bash", "-n", tmp], capture_output=True, text=True)
        if r.returncode != 0:
            issues.append(("error", "bash -n: " + r.stderr.strip()))
    except FileNotFoundError:
        issues.append(("warning", "bash not found; skipping syntax check"))
    finally:
        os.unlink(tmp)
    return issues


def validate_python(content):
    issues = []
    try:
        compile(content, "<string>", "exec")
    except SyntaxError as e:
        issues.append(("error", f"SyntaxError: {e}"))
    return issues


def validate_javascript(content, filename="script.js"):
    issues = []
    # Check if it uses ES module syntax
    is_esm = "import " in content or "export " in content
    suffix = ".mjs" if is_esm else ".js"
    with tempfile.NamedTemporaryFile(mode="w", suffix=suffix, delete=False, encoding="utf-8") as f:
        f.write(content)
        tmp = f.name
    try:
        r = subprocess.run(["node", "--check", tmp], capture_output=True, text=True)
        if r.returncode != 0:
            issues.append(("error", "node --check: " + r.stderr.strip()))
    except FileNotFoundError:
        issues.append(("warning", "node not found; skipping JS syntax check"))
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass
    return issues


def validate(path, content=None, check_executable=False):
    path = pathlib.Path(path)
    if content is None:
        try:
            # Read in binary mode to preserve \r\n for CRLF detection
            raw = path.read_bytes()
            content = raw.decode("utf-8", errors="replace")
        except Exception as e:
            return {"ok": False, "issues": [("error", str(e))]}

    lang = _detect_type(path, content)
    issues = []

    if _check_crlf(content):
        issues.append(("warning", "CRLF line endings detected"))

    shebang_issues = _check_shebang(content, lang)
    for i in shebang_issues:
        issues.append(("warning", i))

    if lang == "bash":
        issues.extend(validate_bash(content))
    elif lang == "python":
        issues.extend(validate_python(content))
    elif lang == "javascript":
        issues.extend(validate_javascript(content, path.name))
    else:
        issues.append(("info", f"unknown language; no syntax check performed"))

    if check_executable and path.exists():
        mode = path.stat().st_mode
        if not (mode & stat.S_IXUSR):
            issues.append(("info", "file is not executable"))

    errors = [i for i in issues if i[0] == "error"]
    return {
        "ok": len(errors) == 0,
        "language": lang,
        "issues": issues,
    }
