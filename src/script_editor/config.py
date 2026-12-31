"""Centralized configuration with environment overrides."""
import os
import pathlib


def _find_prefix():
    """Find Termux $PREFIX or fall back to /usr."""
    return os.environ.get("PREFIX", "/usr")


PREFIX = _find_prefix()


def _find_package_root():
    """Find the package root containing templates/ and VERSION.
    Works in: repo checkout, extracted archive, normal install, --editable install.
    """
    # Walk up from this file looking for VERSION
    here = pathlib.Path(__file__).resolve().parent
    candidates = [
        here.parent.parent,          # src/script_editor -> repo root
        here.parent.parent.parent,   # installed: site-packages/script_editor -> prefix
        pathlib.Path(os.environ.get("SCRIPT_EDITOR_DATA", "")),
        pathlib.Path.home() / ".local" / "share" / "script-editor",
    ]
    for path in candidates:
        if path and (path / "VERSION").exists():
            return path
    # Fallback to repo root relative to this file
    return here.parent.parent


PACKAGE_ROOT = _find_package_root()

SCRIPT_EDITOR_HOME = pathlib.Path(
    os.environ.get("SCRIPT_EDITOR_HOME", pathlib.Path.home() / ".script-editor")
)

SCRIPTS_DIR = SCRIPT_EDITOR_HOME / "scripts"
BACKUPS_DIR = SCRIPT_EDITOR_HOME / "backups"
SERVER_STATE_FILE = SCRIPT_EDITOR_HOME / "server.json"

EXPORT_SDCARD_DIR = pathlib.Path("/sdcard/Download/script-editor")
PREFIX_BIN = pathlib.Path(PREFIX) / "bin"

TEMPLATES_DIR = PACKAGE_ROOT / "templates"
VERSION_FILE = PACKAGE_ROOT / "VERSION"
WEB_DIR = pathlib.Path(__file__).resolve().parent / "web"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_BACKUPS = 20
LAUNCH_CODE_TTL = 60  # seconds

NO_OPEN = os.environ.get("SCRIPT_EDITOR_NO_OPEN", "").lower() in ("1", "true", "yes")


def read_version():
    try:
        return VERSION_FILE.read_text().strip()
    except Exception:
        from script_editor import __version__
        return __version__
