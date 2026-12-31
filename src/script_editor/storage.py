"""Atomic file storage, backups, chmod, path-traversal protection, export."""
import os
import pathlib
import shutil
import stat
import time
from datetime import datetime, timezone


def _resolve_safe(root, target):
    """Resolve target under root, rejecting traversal (follows symlinks for root itself)."""
    root = pathlib.Path(root).resolve()
    target = pathlib.Path(target)
    if not target.is_absolute():
        target = root / target
    resolved = target.resolve()
    # Allow if resolved is under root (resolve root through symlinks too)
    try:
        resolved.relative_to(root)
        return resolved
    except ValueError:
        raise PermissionError(f"Path {target} is outside allowed root {root}")


def normalize_lf(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def atomic_save(path, content, normalize=True, preserve_mode=True):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if normalize:
        content = normalize_lf(content)
    # Preserve existing mode
    old_mode = None
    if preserve_mode and path.exists():
        old_mode = stat.S_IMODE(path.stat().st_mode)
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        if old_mode is not None:
            os.chmod(tmp, old_mode)
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def make_backup(scripts_dir, backups_dir, name, max_backups=20):
    scripts_dir = pathlib.Path(scripts_dir)
    backups_dir = pathlib.Path(backups_dir)
    _resolve_safe(scripts_dir, name)  # raises PermissionError for traversal
    src = scripts_dir / name
    if not src.exists():
        return None
    backups_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_name = f"{name}~{ts}"
    dst = backups_dir / backup_name
    shutil.copy2(src, dst)
    # Prune old backups
    all_backups = sorted(backups_dir.glob(f"{name}~*"))
    while len(all_backups) > max_backups:
        all_backups[0].unlink(missing_ok=True)
        all_backups = all_backups[1:]
    return backup_name


def list_backups(backups_dir, name):
    backups_dir = pathlib.Path(backups_dir)
    return sorted(
        p.name for p in backups_dir.glob(f"{name}~*")
        if p.name != name
    )


def restore_backup(scripts_dir, backups_dir, name, backup_id, max_backups=20):
    scripts_dir = pathlib.Path(scripts_dir)
    backups_dir = pathlib.Path(backups_dir)
    backup_path = _resolve_safe(backups_dir, backup_id)
    # Backup current before restore
    make_backup(scripts_dir, backups_dir, name, max_backups)
    dst = _resolve_safe(scripts_dir, name)
    shutil.copy2(backup_path, dst)


def set_executable(path, executable=True):
    path = pathlib.Path(path)
    mode = stat.S_IMODE(path.stat().st_mode)
    if executable:
        mode |= stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
    else:
        mode &= ~(stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    os.chmod(path, mode)


def save_script(scripts_dir, backups_dir, name, content, make_exec=None,
                normalize=True, max_backups=20):
    scripts_dir = pathlib.Path(scripts_dir)
    path = _resolve_safe(scripts_dir, name)
    make_backup(scripts_dir, backups_dir, name, max_backups)
    atomic_save(path, content, normalize=normalize)
    if make_exec is True:
        set_executable(path, True)
    elif make_exec is False:
        set_executable(path, False)
    # None: preserve
    return path


def delete_script(scripts_dir, backups_dir, name, max_backups=20):
    scripts_dir = pathlib.Path(scripts_dir)
    path = _resolve_safe(scripts_dir, name)
    make_backup(scripts_dir, backups_dir, name, max_backups)
    path.unlink()


def export_sdcard(scripts_dir, name, export_dir, force=False):
    scripts_dir = pathlib.Path(scripts_dir)
    src = _resolve_safe(scripts_dir, name)
    export_dir = pathlib.Path(export_dir)
    export_dir.mkdir(parents=True, exist_ok=True)
    dst = export_dir / name
    if dst.exists() and not force:
        raise FileExistsError(f"{dst} already exists; use --force to overwrite")
    shutil.copy2(src, dst)
    # Cannot chmod +x on /sdcard (FAT/exFAT)
    return dst


def _detect_export_interpreter(src_path, interpreter_path=None):
    """Resolve the absolute interpreter path for export_bin.

    If interpreter_path is given explicitly, validate it exists.
    Otherwise auto-detect from shebang or extension.
    """
    if interpreter_path is not None:
        if not os.path.isfile(interpreter_path):
            raise FileNotFoundError(f"Interpreter not found: {interpreter_path}")
        return interpreter_path

    # Auto-detect from shebang or extension
    src_path = pathlib.Path(src_path)
    content = ""
    try:
        content = src_path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        pass
    first_line = content.splitlines()[0] if content.strip() else ""

    name = None
    if first_line.startswith("#!"):
        shebang = first_line[2:].strip()
        parts = shebang.split()
        if parts:
            # "#!/usr/bin/env python3" -> ["env", "python3"] -> name = "python3"
            # "#!/usr/bin/bash" -> name = "bash" (direct path)
            if len(parts) >= 2 and parts[0].endswith("/env"):
                name = parts[1]
            else:
                # direct path like /usr/bin/bash — use basename
                name = pathlib.Path(parts[0]).name

    if name is None:
        # Extension fallback
        ext = src_path.suffix.lower()
        if ext == ".py":
            name = "python3"
        elif ext in (".js", ".mjs"):
            name = "node"
        elif ext in (".sh", ".bash"):
            name = "bash"
        else:
            name = "bash"

    resolved = shutil.which(name)
    if not resolved:
        raise FileNotFoundError(f"Interpreter '{name}' not found")
    return resolved


def export_bin(scripts_dir, name, bin_dir, force=False, interpreter_path=None):
    scripts_dir = pathlib.Path(scripts_dir)
    src = _resolve_safe(scripts_dir, name)
    bin_dir = pathlib.Path(bin_dir)
    stem = pathlib.Path(name).stem
    dst = bin_dir / stem
    if dst.exists() and not force:
        raise FileExistsError(f"{dst} already exists; use --force to overwrite")
    content = src.read_text(encoding="utf-8")
    # Resolve interpreter (auto-detect or validate explicit)
    abs_interp = _detect_export_interpreter(src, interpreter_path)
    # Rewrite shebang to absolute interpreter path
    lines = content.splitlines(keepends=True)
    if lines and lines[0].startswith("#!"):
        lines[0] = f"#!{abs_interp}\n"
        content = "".join(lines)
    elif lines:
        lines.insert(0, f"#!{abs_interp}\n")
        content = "".join(lines)
    atomic_save(dst, content, normalize=False, preserve_mode=False)
    set_executable(dst, True)
    return dst
