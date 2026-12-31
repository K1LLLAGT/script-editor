"""Tests for templates loading and syntax validity."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest


TEMPLATES_DIR = pathlib.Path(__file__).resolve().parent.parent / "templates"


class TestTemplatesLoad(unittest.TestCase):
    def test_all_templates_exist(self):
        from script_editor.templates import TEMPLATE_METADATA
        for filename in TEMPLATE_METADATA:
            path = TEMPLATES_DIR / filename
            self.assertTrue(path.exists(), f"Template missing: {filename}")

    def test_all_templates_have_content(self):
        from script_editor.templates import list_templates
        templates = list_templates()
        for t in templates:
            self.assertIn("id", t)
            self.assertIn("name", t)
            self.assertIn("language", t)
            self.assertIsInstance(t["content"], str)
            self.assertGreater(len(t["content"]), 0, f"Template {t['id']} is empty")

    def test_get_template_by_id(self):
        from script_editor.templates import get_template
        for tid in ["bash_basic", "bash_termux_notify", "python_cli", "node_cli"]:
            t = get_template(tid)
            self.assertIsNotNone(t, f"Template {tid} not found")
            self.assertEqual(t["id"], tid)

    def test_get_nonexistent_returns_none(self):
        from script_editor.templates import get_template
        self.assertIsNone(get_template("nonexistent_id"))

    def test_templates_json_valid(self):
        import json
        from script_editor.templates import templates_json
        data = json.loads(templates_json())
        self.assertIn("templates", data)
        self.assertGreater(len(data["templates"]), 0)


class TestTemplateSyntax(unittest.TestCase):
    def test_bash_basic_syntax(self):
        path = TEMPLATES_DIR / "bash_basic.sh"
        r = subprocess.run(["bash", "-n", str(path)], capture_output=True)
        self.assertEqual(r.returncode, 0, f"bash -n failed: {r.stderr.decode()}")

    def test_bash_termux_notify_syntax(self):
        path = TEMPLATES_DIR / "bash_termux_notify.sh"
        r = subprocess.run(["bash", "-n", str(path)], capture_output=True)
        self.assertEqual(r.returncode, 0, f"bash -n failed: {r.stderr.decode()}")

    def test_python_cli_syntax(self):
        path = TEMPLATES_DIR / "python_cli.py"
        content = path.read_text(encoding="utf-8")
        try:
            compile(content, str(path), "exec")
        except SyntaxError as e:
            self.fail(f"Python syntax error in python_cli.py: {e}")

    def test_node_cli_syntax(self):
        if not shutil.which("node"):
            self.skipTest("node not installed")
        path = TEMPLATES_DIR / "node_cli.js"
        r = subprocess.run(["node", "--check", str(path)], capture_output=True)
        self.assertEqual(r.returncode, 0, f"node --check failed: {r.stderr.decode()}")

    def test_no_pyc_after_load(self):
        """Loading templates should not create .pyc files in templates/."""
        from script_editor.templates import list_templates
        list_templates()
        pyc_files = list(TEMPLATES_DIR.glob("*.pyc"))
        self.assertEqual(pyc_files, [], f"Unexpected .pyc files: {pyc_files}")
