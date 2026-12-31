"""Tests for opener.py"""
import json
import os
import pathlib
import stat
import tempfile
import threading
import time
import unittest
from http.server import HTTPServer, BaseHTTPRequestHandler
from unittest.mock import patch, MagicMock


class TestShouldAutoOpen(unittest.TestCase):
    def test_no_open_flag_returns_false(self):
        from script_editor.opener import should_auto_open
        self.assertFalse(should_auto_open(no_open_flag=True))

    def test_env_no_open_returns_false(self):
        from script_editor.opener import should_auto_open
        self.assertFalse(should_auto_open(env={"SCRIPT_EDITOR_NO_OPEN": "1"}))

    def test_open_flag_returns_true(self):
        from script_editor.opener import should_auto_open
        self.assertTrue(should_auto_open(open_flag=True, env={}))

    def test_ci_env_returns_false(self):
        from script_editor.opener import should_auto_open
        self.assertFalse(should_auto_open(env={"CI": "true"}))

    def test_ssh_connection_returns_false(self):
        from script_editor.opener import should_auto_open
        self.assertFalse(should_auto_open(env={"SSH_CONNECTION": "some_value"}))

    def test_no_special_env_returns_true(self):
        from script_editor.opener import should_auto_open
        self.assertTrue(should_auto_open(env={}))


class TestOpenInBrowser(unittest.TestCase):
    def test_rejects_ftp_url(self):
        from script_editor.opener import open_in_browser
        ok, msg = open_in_browser("ftp://example.com/file")
        self.assertFalse(ok)
        self.assertIn("rejected", msg)

    def test_rejects_file_url(self):
        from script_editor.opener import open_in_browser
        ok, msg = open_in_browser("file:///etc/passwd")
        self.assertFalse(ok)
        self.assertIn("rejected", msg)

    def test_accepts_http_url(self):
        from script_editor.opener import open_in_browser
        # Patch all subprocess.run calls to simulate failure without opening anything
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=1)
            with patch("webbrowser.open", return_value=True) as mock_wb:
                ok, method = open_in_browser("http://127.0.0.1:8765")
                self.assertTrue(ok)
                self.assertEqual(method, "webbrowser")


class TestServerState(unittest.TestCase):
    def test_write_server_state_creates_0600(self):
        from script_editor.opener import write_server_state, read_server_state
        with tempfile.TemporaryDirectory() as td:
            state_file = pathlib.Path(td) / "server.json"
            write_server_state(state_file, {"pid": 1234, "port": 8765})
            mode = stat.S_IMODE(state_file.stat().st_mode)
            self.assertEqual(mode, 0o600)

    def test_read_server_state(self):
        from script_editor.opener import write_server_state, read_server_state
        with tempfile.TemporaryDirectory() as td:
            sf = pathlib.Path(td) / "server.json"
            write_server_state(sf, {"pid": 42, "token": "abc"})
            data = read_server_state(sf)
            self.assertEqual(data["pid"], 42)
            self.assertEqual(data["token"], "abc")

    def test_read_missing_returns_none(self):
        from script_editor.opener import read_server_state
        data = read_server_state("/nonexistent/path/server.json")
        self.assertIsNone(data)

    def test_clear_server_state(self):
        from script_editor.opener import write_server_state, clear_server_state
        with tempfile.TemporaryDirectory() as td:
            sf = pathlib.Path(td) / "server.json"
            write_server_state(sf, {"pid": 1})
            self.assertTrue(sf.exists())
            clear_server_state(sf)
            self.assertFalse(sf.exists())

    def test_clear_nonexistent_silent(self):
        from script_editor.opener import clear_server_state
        clear_server_state("/nonexistent/server.json")  # should not raise


class TestWaitForServer(unittest.TestCase):
    def test_wait_success(self):
        from script_editor.opener import wait_for_server

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = b'{"app": "script-editor", "ok": true}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        srv = HTTPServer(("127.0.0.1", 0), Handler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever)
        t.daemon = True
        t.start()
        try:
            ok = wait_for_server(f"http://127.0.0.1:{port}", timeout=5.0)
            self.assertTrue(ok)
        finally:
            srv.shutdown()

    def test_wait_timeout(self):
        from script_editor.opener import wait_for_server
        ok = wait_for_server("http://127.0.0.1:1", timeout=0.5)
        self.assertFalse(ok)


class TestFindRunningServer(unittest.TestCase):
    def test_stale_pid_cleanup(self):
        from script_editor.opener import find_running_server, write_server_state
        with tempfile.TemporaryDirectory() as td:
            sf = pathlib.Path(td) / "server.json"
            write_server_state(sf, {
                "pid": 999999999,  # definitely dead
                "host": "127.0.0.1",
                "port": 59998,
                "token": "tok",
            })
            state, found_sf = find_running_server(td)
            self.assertIsNone(state)
            self.assertFalse(sf.exists())


class TestWakeLock(unittest.TestCase):
    def test_acquire_wake_lock_no_error(self):
        from script_editor.opener import acquire_wake_lock
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            acquire_wake_lock()
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        self.assertEqual(args[0], "termux-wake-lock")

    def test_release_wake_lock_no_error(self):
        from script_editor.opener import release_wake_lock
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            release_wake_lock()
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        self.assertEqual(args[0], "termux-wake-unlock")

    def test_acquire_missing_binary(self):
        from script_editor.opener import acquire_wake_lock
        with patch("subprocess.run", side_effect=FileNotFoundError):
            acquire_wake_lock()  # should not raise
