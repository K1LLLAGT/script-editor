"""Tests for runner.py"""
import os
import pathlib
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


class TestRunCLI(unittest.TestCase):
    def _write_script(self, tmpdir, name, content, executable=False):
        p = pathlib.Path(tmpdir) / name
        p.write_text(content)
        if executable:
            p.chmod(p.stat().st_mode | 0o755)
        return p

    def test_confirmation_required_cancel(self):
        from script_editor.runner import run_cli
        with tempfile.TemporaryDirectory() as td:
            p = self._write_script(td, "test.sh", "#!/usr/bin/env bash\nexit 0\n")
            with patch("builtins.input", return_value="n"):
                ret = run_cli(str(p), confirmed=False, yes=False)
            self.assertEqual(ret, 1)

    def test_yes_flag_skips_confirmation(self):
        from script_editor.runner import run_cli
        with tempfile.TemporaryDirectory() as td:
            p = self._write_script(td, "exit0.sh", "#!/usr/bin/env bash\nexit 0\n")
            ret = run_cli(str(p), yes=True)
            self.assertEqual(ret, 0)

    def test_nonzero_exit_code(self):
        from script_editor.runner import run_cli
        with tempfile.TemporaryDirectory() as td:
            p = self._write_script(td, "exit42.py", f"#!/usr/bin/env {sys.executable}\nimport sys; sys.exit(42)\n")
            ret = run_cli(str(p), yes=True)
            self.assertEqual(ret, 42)


class TestRunWeb(unittest.TestCase):
    def _write_script(self, tmpdir, name, content):
        p = pathlib.Path(tmpdir) / name
        p.write_text(content)
        return p

    def test_success(self):
        from script_editor.runner import run_web
        with tempfile.TemporaryDirectory() as td:
            p = self._write_script(td, "hello.py", f"#!/usr/bin/env {sys.executable}\nprint('hello')\n")
            result = run_web(str(p), timeout=10)
            self.assertTrue(result["ok"])
            self.assertIn("hello", result["stdout"])

    def test_exit_code_passthrough(self):
        from script_editor.runner import run_web
        with tempfile.TemporaryDirectory() as td:
            p = self._write_script(td, "fail.py", f"#!/usr/bin/env {sys.executable}\nimport sys; sys.exit(7)\n")
            result = run_web(str(p), timeout=10)
            self.assertFalse(result["ok"])
            self.assertEqual(result["returncode"], 7)

    def test_timeout_kills_process(self):
        from script_editor.runner import run_web
        with tempfile.TemporaryDirectory() as td:
            # Script that sleeps for 60s
            p = self._write_script(td, "sleep.py", f"#!/usr/bin/env {sys.executable}\nimport time; time.sleep(60)\n")
            start = time.monotonic()
            result = run_web(str(p), timeout=1)
            elapsed = time.monotonic() - start
            self.assertTrue(result["truncated"])
            self.assertLess(elapsed, 10)  # should finish well under 10s

    def test_output_truncation(self):
        from script_editor.runner import run_web, MAX_OUTPUT
        with tempfile.TemporaryDirectory() as td:
            # Script that outputs more than MAX_OUTPUT bytes
            p = self._write_script(td, "bigout.py",
                f"#!/usr/bin/env {sys.executable}\nprint('x' * {MAX_OUTPUT + 1000})\n")
            result = run_web(str(p), timeout=10)
            total = len(result["stdout"]) + len(result["stderr"])
            self.assertLessEqual(total, MAX_OUTPUT)
            self.assertTrue(result["truncated"])

    def test_stderr_captured(self):
        from script_editor.runner import run_web
        with tempfile.TemporaryDirectory() as td:
            p = self._write_script(td, "err.py",
                f"#!/usr/bin/env {sys.executable}\nimport sys; sys.stderr.write('error msg\\n')\n")
            result = run_web(str(p), timeout=10)
            self.assertIn("error msg", result["stderr"])


class TestRunWebWithArgs(unittest.TestCase):
    def test_args_passed_to_script(self):
        """run_web forwards args to the script."""
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "echo_arg.sh"
            p.write_text("#!/bin/sh\necho \"ARG:$1\"\n")
            p.chmod(0o755)
            import shutil
            sh = shutil.which("sh") or shutil.which("bash")
            if not sh:
                self.skipTest("sh not found")
            from script_editor import runner
            result = runner.run_web(p, timeout=5, args=["hello"])
            self.assertIn("ARG:hello", result["stdout"])

    def test_no_args_still_works(self):
        """run_web with args=None behaves as before."""
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "plain.sh"
            p.write_text("#!/bin/sh\necho ok\n")
            p.chmod(0o755)
            import shutil
            if not shutil.which("sh"):
                self.skipTest("sh not found")
            from script_editor import runner
            result = runner.run_web(p, timeout=5)
            self.assertTrue(result["ok"])


class TestRunWebBoundedMemory(unittest.TestCase):
    def test_large_output_bounded(self):
        """Output much larger than MAX_OUTPUT must still return bounded result."""
        from script_editor.runner import run_web, MAX_OUTPUT
        import sys, pathlib, tempfile
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "big.py"
            p.write_text(
                f"#!/usr/bin/env {sys.executable}\n"
                f"import sys\n"
                f"sys.stdout.write('x' * {MAX_OUTPUT * 10})\n"
            )
            result = run_web(str(p), timeout=15)
            total = len(result['stdout']) + len(result['stderr'])
            self.assertLessEqual(total, MAX_OUTPUT)
            self.assertTrue(result['truncated'])
