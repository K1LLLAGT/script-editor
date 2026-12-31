"""HTTP server for the Script Editor web UI."""
import http.server
import json
import mimetypes
import os
import pathlib
import secrets
import signal
import socket
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from functools import partial
from http import HTTPStatus

from script_editor.config import (
    DEFAULT_HOST, DEFAULT_PORT, MAX_BODY_SIZE, LAUNCH_CODE_TTL,
    SCRIPT_EDITOR_HOME, SCRIPTS_DIR, BACKUPS_DIR, WEB_DIR, MAX_BACKUPS,
    read_version,
)
from script_editor import __version__
from script_editor.opener import (
    write_server_state, clear_server_state, acquire_wake_lock, release_wake_lock
)
from script_editor import storage, validator, runner, templates as tmpl


_SAFE_HOSTS = {"127.0.0.1", "localhost", "[::1]", "::1"}
_MIME_OVERRIDES = {
    ".js": "application/javascript",
    ".css": "text/css",
    ".webmanifest": "application/manifest+json",
    ".svg": "image/svg+xml",
    ".json": "application/json",
    ".html": "text/html; charset=utf-8",
}
_SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
        "frame-ancestors 'none';"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


def _find_free_port(host, preferred):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, preferred))
        port = s.getsockname()[1]
        s.close()
        return port
    except OSError:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind((host, 0))
        port = s.getsockname()[1]
        s.close()
        return port


class ScriptEditorServer:
    def __init__(self, host=DEFAULT_HOST, port=DEFAULT_PORT, lan=False,
                 allow_origins=None, no_wakelock=False, state_file=None,
                 scripts_dir=None, backups_dir=None):
        self.host = host
        self.port = _find_free_port(host, port)
        if self.port != port and port != DEFAULT_PORT:
            print(f"Port {port} busy; using {self.port}", file=sys.stderr)
        elif self.port != port:
            print(f"Port {port} busy; using {self.port}")
        self.lan = lan
        self.allow_origins = set(allow_origins or [])
        self.no_wakelock = no_wakelock
        self.session_token = secrets.token_urlsafe(32)
        self.launch_codes = {}  # code -> expiry timestamp
        self._lock = threading.Lock()
        self.state_file = pathlib.Path(state_file) if state_file else SCRIPT_EDITOR_HOME / "server.json"
        self.scripts_dir = pathlib.Path(scripts_dir) if scripts_dir else SCRIPTS_DIR
        self.backups_dir = pathlib.Path(backups_dir) if backups_dir else BACKUPS_DIR
        self.scripts_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)
        self._httpd = None
        self._thread = None
        self.version = read_version()

    def mint_launch_code(self):
        code = secrets.token_urlsafe(24)
        with self._lock:
            # Clean expired codes
            now = time.time()
            self.launch_codes = {c: e for c, e in self.launch_codes.items() if e > now}
            self.launch_codes[code] = now + LAUNCH_CODE_TTL
        return code

    def consume_launch_code(self, code):
        with self._lock:
            expiry = self.launch_codes.pop(code, None)
            if expiry is None:
                return False
            if time.time() > expiry:
                return False
            return True

    def _check_token(self, handler):
        token = handler.headers.get("X-Script-Editor-Token") or ""
        if not token:
            auth = handler.headers.get("Authorization", "")
            if auth.startswith("Bearer "):
                token = auth[7:]
        return secrets.compare_digest(token, self.session_token)

    def start(self):
        handler = partial(ScriptEditorHandler, server_instance=self)
        self._httpd = http.server.ThreadingHTTPServer((self.host, self.port), handler)
        if not self.no_wakelock:
            acquire_wake_lock()
        write_server_state(self.state_file, {
            "pid": os.getpid(),
            "host": self.host,
            "port": self.port,
            "token": self.session_token,
            "version": self.version,
            "started_at": datetime.now(timezone.utc).isoformat(),
        })
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, self._handle_signal)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self):
        if self._httpd:
            self._httpd.shutdown()
        clear_server_state(self.state_file)
        if not self.no_wakelock:
            release_wake_lock()

    def _handle_signal(self, signum, frame):
        threading.Thread(target=self.stop).start()
        sys.exit(0)

    def serve_forever(self):
        self.start()
        self._thread.join()


class ScriptEditorHandler(http.server.BaseHTTPRequestHandler):
    def __init__(self, *args, server_instance=None, **kwargs):
        self._srv = server_instance
        super().__init__(*args, **kwargs)

    def log_message(self, fmt, *args):
        # Redact query strings from logs
        if args:
            args = list(args)
            if args and isinstance(args[0], str) and "?" in args[0]:
                args[0] = args[0].split("?")[0] + "?[redacted]"
            args = tuple(args)
        super().log_message(fmt, *args)

    def _send_security_headers(self):
        for k, v in _SECURITY_HEADERS.items():
            self.send_header(k, v)

    def _check_host(self):
        raw = self.headers.get("Host", "").lower()
        if raw.startswith("["):
            close = raw.find("]")
            host = "[" + raw[1:close] + "]" if close != -1 else raw
        else:
            host = raw.split(":")[0]
        if host in _SAFE_HOSTS:
            return True
        if self._srv.lan:
            import re
            if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host):
                return True
        return False

    def _check_origin(self):
        origin = self.headers.get("Origin")
        if origin is None:
            return True  # Non-browser or same-origin navigation
        if origin in self._srv.allow_origins:
            return True
        host = self.headers.get("Host", "")
        expected = f"http://{host}"
        return origin == expected

    def _send_json(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self._send_security_headers()
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, code, message):
        self._send_json(code, {"error": message})

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_BODY_SIZE:
            self._send_error_json(413, "Request body too large")
            return None
        return self.rfile.read(length)

    def do_GET(self):
        if not self._check_host():
            self._send_error_json(403, "Forbidden: invalid Host header")
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        # Launch code redirect
        if path == "/open":
            params = urllib.parse.parse_qs(parsed.query)
            code = params.get("code", [""])[0]
            if self._srv.consume_launch_code(code):
                token = self._srv.session_token
                self.send_response(302)
                self.send_header("Location", f"./#token={token}")
                self.send_header("Cache-Control", "no-store")
                self._send_security_headers()
                self.end_headers()
            else:
                body = b"<html><body><h1>Link expired or already used</h1><p>Run <code>script-editor</code> again to get a new link.</p></body></html>"
                self.send_response(403)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self._send_security_headers()
                self.end_headers()
                self.wfile.write(body)
            return

        # Templates JSON (accessible without auth for standalone mode)
        if path == "/templates.json":
            body = tmpl.templates_json().encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self._send_security_headers()
            self.send_header("Cache-Control", "public, max-age=3600")
            self.end_headers()
            self.wfile.write(body)
            return

        # API routes
        if path == "/api/health":
            self._send_json(200, {
                "ok": True,
                "app": "script-editor",
                "mode": "termux-server",
                "auth_required": True,
                "version": self._srv.version,
            })
            return

        if path.startswith("/api/"):
            if not self._check_origin():
                self._send_error_json(403, "Forbidden: cross-origin request")
                return
            if not self._srv._check_token(self):
                self._send_error_json(401, "Unauthorized")
                return
            self._handle_api_get(path, parsed)
            return

        # Static files
        self._serve_static(path)

    def do_POST(self):
        if not self._check_host():
            self._send_error_json(403, "Forbidden: invalid Host header")
            return
        if not self._check_origin():
            self._send_error_json(403, "Forbidden: cross-origin request")
            return
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/"):
            if path != "/api/health":
                if not self._srv._check_token(self):
                    self._send_error_json(401, "Unauthorized")
                    return
            self._handle_api_post(path)
        else:
            self._send_error_json(404, "Not found")

    def _handle_api_get(self, path, parsed=None):
        if path == "/api/session":
            self._send_json(200, {"pid": os.getpid(), "version": self._srv.version})
        elif path == "/api/list":
            scripts = []
            sd = self._srv.scripts_dir
            if sd.exists():
                for p in sorted(sd.iterdir()):
                    if p.is_file():
                        st = p.stat()
                        scripts.append({
                            "name": p.name,
                            "size": st.st_size,
                            "executable": bool(st.st_mode & 0o111),
                            "modified": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                        })
            self._send_json(200, {"scripts": scripts})
        elif path.startswith("/api/read/"):
            name = urllib.parse.unquote(path[len("/api/read/"):])
            try:
                p = storage._resolve_safe(self._srv.scripts_dir, name)
                content = p.read_text(encoding="utf-8")
                st = p.stat()
                self._send_json(200, {
                    "name": name,
                    "content": content,
                    "executable": bool(st.st_mode & 0o111),
                })
            except (PermissionError, FileNotFoundError) as e:
                self._send_error_json(404 if isinstance(e, FileNotFoundError) else 403, str(e))
        elif path.startswith("/api/backups/"):
            name = urllib.parse.unquote(path[len("/api/backups/"):])
            backups = storage.list_backups(self._srv.backups_dir, name)
            self._send_json(200, {"name": name, "backups": backups})
        elif path == "/api/search":
            import re as _re
            q = ""
            if parsed:
                q = urllib.parse.parse_qs(parsed.query).get("q", [""])[0]
            if not q:
                self._send_error_json(400, "q parameter required")
                return
            try:
                pattern = _re.compile(_re.escape(q), _re.IGNORECASE)
            except _re.error:
                self._send_error_json(400, "Invalid search pattern")
                return
            results = []
            total_matches = 0
            sd = self._srv.scripts_dir
            if sd.exists():
                for p in sorted(sd.iterdir()):
                    if not p.is_file():
                        continue
                    try:
                        content = p.read_text(encoding="utf-8", errors="replace")
                        matches = []
                        for i, line in enumerate(content.splitlines(), 1):
                            if pattern.search(line):
                                matches.append({"line": i, "text": line[:200]})
                                if len(matches) >= 50:
                                    break
                        if matches:
                            results.append({"name": p.name, "matches": matches})
                            total_matches += len(matches)
                            if total_matches >= 200:
                                break
                    except Exception:
                        continue
            self._send_json(200, {"query": q, "results": results})
        else:
            self._send_error_json(404, "API endpoint not found")

    def _handle_api_post(self, path):
        if path == "/api/shutdown":
            self._send_json(200, {"ok": True})
            threading.Thread(target=self._srv.stop).start()
        elif path == "/api/launch-code":
            code = self._srv.mint_launch_code()
            host = self.headers.get("Host", f"{self._srv.host}:{self._srv.port}")
            self._send_json(200, {
                "code": code,
                "url": f"http://{host}/open?code={code}",
            })
        elif path == "/api/save":
            body = self._read_body()
            if body is None:
                return
            try:
                data = json.loads(body)
                name = data["name"]
                content = data["content"]
                make_exec = data.get("executable")
                storage.save_script(
                    self._srv.scripts_dir, self._srv.backups_dir,
                    name, content, make_exec=make_exec,
                    max_backups=MAX_BACKUPS,
                )
                self._send_json(200, {"ok": True, "name": name})
            except (KeyError, json.JSONDecodeError) as e:
                self._send_error_json(400, str(e))
            except PermissionError as e:
                self._send_error_json(403, str(e))
        elif path == "/api/delete":
            body = self._read_body()
            if body is None:
                return
            try:
                data = json.loads(body)
                name = data["name"]
                storage.delete_script(self._srv.scripts_dir, self._srv.backups_dir, name)
                self._send_json(200, {"ok": True})
            except (KeyError, json.JSONDecodeError) as e:
                self._send_error_json(400, str(e))
            except (FileNotFoundError, PermissionError) as e:
                code = 404 if isinstance(e, FileNotFoundError) else 403
                self._send_error_json(code, str(e))
        elif path == "/api/validate":
            body = self._read_body()
            if body is None:
                return
            try:
                data = json.loads(body)
                name = data.get("name", "script.sh")
                content = data["content"]
                result = validator.validate(pathlib.Path(name), content=content)
                self._send_json(200, result)
            except (KeyError, json.JSONDecodeError) as e:
                self._send_error_json(400, str(e))
        elif path == "/api/run":
            body = self._read_body()
            if body is None:
                return
            try:
                data = json.loads(body)
                if not data.get("confirm"):
                    self._send_error_json(400, "confirm flag required")
                    return
                name = data["name"]
                p = storage._resolve_safe(self._srv.scripts_dir, name)
                timeout = int(data.get("timeout", 30))
                args = data.get("args")
                if args is not None:
                    if not isinstance(args, list):
                        self._send_error_json(400, "args must be a list")
                        return
                    args = [str(a) for a in args]
                result = runner.run_web(p, timeout=timeout, args=args)
                self._send_json(200, result)
            except (KeyError, json.JSONDecodeError) as e:
                self._send_error_json(400, str(e))
            except PermissionError as e:
                self._send_error_json(403, str(e))
        elif path == "/api/restore-backup":
            body = self._read_body()
            if body is None:
                return
            try:
                data = json.loads(body)
                name = data["name"]
                backup_id = data["backup_id"]
                storage.restore_backup(
                    self._srv.scripts_dir, self._srv.backups_dir,
                    name, backup_id
                )
                self._send_json(200, {"ok": True})
            except (KeyError, json.JSONDecodeError) as e:
                self._send_error_json(400, str(e))
            except (FileNotFoundError, PermissionError) as e:
                code = 404 if isinstance(e, FileNotFoundError) else 403
                self._send_error_json(code, str(e))
        elif path == "/api/new":
            body = self._read_body()
            if body is None:
                return
            try:
                data = json.loads(body)
                name = data["name"]
                template_id = data.get("template")
                if template_id:
                    t = tmpl.get_template(template_id)
                    content = t["content"] if t else ""
                else:
                    content = ""
                p = storage._resolve_safe(self._srv.scripts_dir, name)
                if p.exists():
                    self._send_error_json(409, f"{name} already exists")
                    return
                storage.atomic_save(p, content)
                self._send_json(200, {"ok": True, "name": name})
            except (KeyError, json.JSONDecodeError) as e:
                self._send_error_json(400, str(e))
            except PermissionError as e:
                self._send_error_json(403, str(e))
        elif path == "/api/export":
            body = self._read_body()
            if body is None:
                return
            try:
                data = json.loads(body)
                name = data["name"]
                dest = data["dest"]  # "sdcard" or "bin"
                force = data.get("force", False)
                from script_editor.config import EXPORT_SDCARD_DIR, PREFIX_BIN
                if dest == "sdcard":
                    dst = storage.export_sdcard(
                        self._srv.scripts_dir, name, EXPORT_SDCARD_DIR, force=force
                    )
                    self._send_json(200, {"ok": True, "path": str(dst)})
                elif dest == "bin":
                    dst = storage.export_bin(
                        self._srv.scripts_dir, name, PREFIX_BIN,
                        force=force,
                    )
                    self._send_json(200, {"ok": True, "path": str(dst)})
                else:
                    self._send_error_json(400, "dest must be 'sdcard' or 'bin'")
            except (KeyError, json.JSONDecodeError) as e:
                self._send_error_json(400, str(e))
            except FileNotFoundError as e:
                self._send_error_json(400, str(e))
            except FileExistsError as e:
                self._send_error_json(409, str(e))
            except PermissionError as e:
                self._send_error_json(403, str(e))
        else:
            self._send_error_json(404, "API endpoint not found")

    def _serve_static(self, path):
        # Normalize path
        if path == "/" or path == "":
            path = "/index.html"
        # Strip leading slash
        rel = path.lstrip("/")
        file_path = WEB_DIR / rel
        # Safety check
        try:
            file_path.resolve().relative_to(WEB_DIR.resolve())
        except ValueError:
            self._send_error_json(403, "Forbidden")
            return
        if not file_path.exists() or not file_path.is_file():
            # Fallback to index.html for SPA routing
            file_path = WEB_DIR / "index.html"
        ext = file_path.suffix.lower()
        mime = _MIME_OVERRIDES.get(ext, mimetypes.guess_type(str(file_path))[0] or "application/octet-stream")
        try:
            data = file_path.read_bytes()
        except Exception as e:
            self._send_error_json(500, str(e))
            return
        if rel == "sw.js":
            data = data.replace(b"__APP_VERSION__", self._srv.version.encode())
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self._send_security_headers()
        if ext in (".html",):
            self.send_header("Cache-Control", "no-cache")
        elif ext in (".webmanifest",):
            self.send_header("Cache-Control", "no-cache")
        else:
            self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(data)
