"""Load script templates from the templates/ directory."""
import pathlib
import json
from script_editor.config import TEMPLATES_DIR


TEMPLATE_METADATA = {
    "bash_basic.sh": {
        "id": "bash_basic",
        "name": "Bash Basic",
        "description": "Bash script with set -euo pipefail, argument parsing, and help flag",
        "language": "bash",
    },
    "bash_termux_notify.sh": {
        "id": "bash_termux_notify",
        "name": "Bash Termux Notify",
        "description": "Bash script using termux-notification/termux-toast with fallback",
        "language": "bash",
    },
    "python_cli.py": {
        "id": "python_cli",
        "name": "Python CLI",
        "description": "Python CLI script with argparse, main(), and exit codes",
        "language": "python",
    },
    "node_cli.js": {
        "id": "node_cli",
        "name": "Node CLI",
        "description": "Minimal Node.js CLI starter",
        "language": "javascript",
    },
}


def list_templates():
    result = []
    for filename, meta in TEMPLATE_METADATA.items():
        path = TEMPLATES_DIR / filename
        content = ""
        if path.exists():
            content = path.read_text(encoding="utf-8")
        result.append({**meta, "filename": filename, "content": content})
    return result


def get_template(template_id):
    for filename, meta in TEMPLATE_METADATA.items():
        if meta["id"] == template_id:
            path = TEMPLATES_DIR / filename
            content = path.read_text(encoding="utf-8") if path.exists() else ""
            return {**meta, "filename": filename, "content": content}
    return None


def templates_json():
    return json.dumps({"templates": list_templates()}, indent=2)
