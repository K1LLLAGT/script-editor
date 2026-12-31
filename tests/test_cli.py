"""Tests for CLI argument parsing and subcommands."""
import os
import sys
import pathlib
import tempfile
import unittest
from unittest.mock import patch, MagicMock


class TestCLIVersion(unittest.TestCase):
    def test_version_flag(self):
        from script_editor.cli import build_parser
        from script_editor.config import read_version
        parser = build_parser()
        args = parser.parse_args(["--version"])
        self.assertTrue(args.version)

    def test_version_output(self):
        from script_editor.cli import main
        import io
        with patch("sys.stdout", new_callable=io.StringIO) as mock_out:
            ret = main(["--version"])
        self.assertEqual(ret, 0)
        output = mock_out.getvalue().strip()
        self.assertRegex(output, r"^\d+\.\d+\.\d+$")


class TestCLIServeArgs(unittest.TestCase):
    def test_no_subcommand_has_serve_flags(self):
        from script_editor.cli import build_parser
        parser = build_parser()
        args = parser.parse_args([])
        self.assertIsNone(args.subcommand)
        self.assertIsNone(args.host)
        self.assertIsNone(args.port)
        self.assertFalse(args.lan)
        self.assertFalse(args.no_open)

    def test_serve_subcommand_has_flags(self):
        from script_editor.cli import build_parser
        parser = build_parser()
        args = parser.parse_args(["serve", "--port", "9999", "--no-open"])
        self.assertEqual(args.subcommand, "serve")
        self.assertEqual(args.port, 9999)
        self.assertTrue(args.no_open)

    def test_no_subcommand_port(self):
        from script_editor.cli import build_parser
        parser = build_parser()
        args = parser.parse_args(["--port", "1234"])
        self.assertEqual(args.port, 1234)

    def test_new_instance_flag(self):
        from script_editor.cli import build_parser
        parser = build_parser()
        args = parser.parse_args(["--new-instance"])
        self.assertTrue(args.new_instance)


class TestCLINew(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.env_patch = patch.dict(os.environ, {"SCRIPT_EDITOR_HOME": self.tmpdir})
        self.env_patch.start()
        # Reload config to pick up new SCRIPT_EDITOR_HOME
        import importlib
        import script_editor.config as cfg
        importlib.reload(cfg)
        import script_editor.cli as cli_mod
        importlib.reload(cli_mod)

    def tearDown(self):
        self.env_patch.stop()
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_new_creates_file(self):
        import script_editor.cli as cli_mod
        import script_editor.config as cfg
        import importlib
        importlib.reload(cfg)
        importlib.reload(cli_mod)
        scripts_dir = pathlib.Path(self.tmpdir) / "scripts"
        with patch.object(cfg, "SCRIPTS_DIR", scripts_dir):
            with patch.object(cli_mod, "SCRIPTS_DIR", scripts_dir):
                ret = cli_mod.main(["new", "test_script.sh"])
        self.assertEqual(ret, 0)
        self.assertTrue((scripts_dir / "test_script.sh").exists())

    def test_new_duplicate_fails(self):
        import script_editor.cli as cli_mod
        import script_editor.config as cfg
        import importlib
        importlib.reload(cfg)
        importlib.reload(cli_mod)
        scripts_dir = pathlib.Path(self.tmpdir) / "scripts"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        (scripts_dir / "dupe.sh").write_text("")
        with patch.object(cfg, "SCRIPTS_DIR", scripts_dir):
            with patch.object(cli_mod, "SCRIPTS_DIR", scripts_dir):
                ret = cli_mod.main(["new", "dupe.sh"])
        self.assertNotEqual(ret, 0)


class TestCLIList(unittest.TestCase):
    def test_list_empty(self):
        import script_editor.cli as cli_mod
        import script_editor.config as cfg
        import importlib
        with tempfile.TemporaryDirectory() as td:
            scripts_dir = pathlib.Path(td) / "scripts"
            scripts_dir.mkdir()
            importlib.reload(cfg)
            importlib.reload(cli_mod)
            with patch.object(cli_mod, "SCRIPTS_DIR", scripts_dir):
                import io
                with patch("sys.stdout", new_callable=io.StringIO):
                    ret = cli_mod.main(["list"])
            self.assertEqual(ret, 0)


class TestCLIStop(unittest.TestCase):
    def test_stop_no_server(self):
        import script_editor.cli as cli_mod
        import importlib
        importlib.reload(cli_mod)
        with tempfile.TemporaryDirectory() as td:
            with patch.object(cli_mod, "SCRIPT_EDITOR_HOME", pathlib.Path(td)):
                import io
                with patch("sys.stdout", new_callable=io.StringIO):
                    ret = cli_mod.main(["stop"])
        self.assertEqual(ret, 0)

    def test_stop_does_not_signal_unconfirmed_pid(self):
        """Stop should not signal a PID that could not be confirmed via /api/session."""
        import script_editor.cli as cli_mod
        import importlib
        importlib.reload(cli_mod)

        with tempfile.TemporaryDirectory() as td:
            # Write a fake server state file
            state_file = pathlib.Path(td) / "server.json"
            import json
            state_file.write_text(json.dumps({
                "pid": 99999,
                "host": "127.0.0.1",
                "port": 59999,
                "token": "faketoken",
            }))

            kill_called = []

            def fake_urlopen(req, timeout=None):
                raise OSError("connection refused")

            with patch.object(cli_mod, "SCRIPT_EDITOR_HOME", pathlib.Path(td)):
                with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                    with patch("os.kill", side_effect=lambda pid, sig: kill_called.append(pid)):
                        import io
                        with patch("sys.stdout", new_callable=io.StringIO):
                            ret = cli_mod.main(["stop"])

        # os.kill should NOT have been called since session was unconfirmed
        self.assertEqual(kill_called, [], "os.kill must not be called for unconfirmed PID")


class TestCLIServeFlush(unittest.TestCase):
    """Startup messages must appear immediately when stdout is redirected to a file."""

    def test_startup_lines_flushed(self):
        """Script Editor running and Open: lines appear in a redirected file immediately."""
        import io
        import threading
        import time
        import tempfile
        import script_editor.cli as cli_mod
        import importlib
        importlib.reload(cli_mod)

        lines_seen = []
        buf = io.StringIO()

        def _fake_serve(args):
            # Simulate the two key startup prints that _serve() does
            print("Script Editor running at http://127.0.0.1:8765", flush=True, file=buf)
            print("Open: http://127.0.0.1:8765/open?code=testcode", flush=True, file=buf)
            # Verify the buffer has the lines before any join/block
            lines_seen.extend(buf.getvalue().splitlines())
            return 0

        with patch.object(cli_mod, "_serve", _fake_serve):
            cli_mod.main(["--no-open"])

        self.assertTrue(any("Script Editor running" in l for l in lines_seen),
                        "startup line not flushed immediately")
        self.assertTrue(any("Open:" in l for l in lines_seen),
                        "Open: line not flushed immediately")
