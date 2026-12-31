# Security Policy

## Security Model

Script Editor is designed to run on a local device (Termux on Android or a
developer machine). The following security measures are implemented:

### Network Binding

- By default, the server binds to `127.0.0.1` (loopback only).
  It is not accessible from the network.
- `--lan` mode binds to `0.0.0.0` and enables LAN IP access. Use with caution
  on shared networks. A warning is printed.

### Authentication

- Each server session generates a cryptographically random session token
  (`secrets.token_urlsafe(32)`).
- All `/api/*` endpoints (except `/api/health`) require the token via
  `X-Script-Editor-Token` header or `Authorization: Bearer` header.
- Token comparison uses `secrets.compare_digest` to prevent timing attacks.
- One-time launch codes (`/open?code=...`) expire after 60 seconds and are
  consumed on first use, preventing reuse.

### Host Header Validation

All requests are validated against an allowlist of safe Host values
(`127.0.0.1`, `localhost`, `::1`). This prevents DNS rebinding attacks where
a malicious site could redirect a browser to the local server.

### Origin Header Validation

Cross-origin requests are blocked unless the `Origin` matches the server's
own `Host` header or is explicitly in the allow-origins list. This prevents
CSRF from other browser tabs.

### Content Security Policy

The web UI includes a strict CSP:

```
default-src 'self'; script-src 'self'; style-src 'self';
img-src 'self' data:; connect-src 'self'; font-src 'self';
frame-ancestors 'none';
```

No external resources, no inline scripts, no framing.

### Path Traversal Protection

All file operations resolve paths under the scripts directory using
`pathlib.Path.resolve()` and reject any path that escapes the root.
`../` traversal and absolute paths pointing outside the sandbox are rejected
with a `PermissionError`.

### Log Redaction

Query strings are stripped from server access logs to prevent session tokens
from appearing in log output.

### State Files

Server state files (containing the session token and PID) are written with
`O_CREAT | O_WRONLY | O_TRUNC` and mode `0o600` (owner read/write only).

### Script Execution Risk

The `/api/run` endpoint executes scripts on the device. This is intentional
and expected behavior, but:

- A `confirm: true` flag must be sent in the request body.
- Scripts run as the same user as the server process.
- Output is capped at 100 KB.
- Execution is killed with `SIGKILL` after a configurable timeout (default 30s).

**Do not expose the server to untrusted networks.** The session token provides
authentication, but the server is not hardened for public internet exposure.

## Supported Versions

| Version | Supported |
|---------|-----------|
| 0.1.x   | Yes       |

## Reporting a Vulnerability

Please report security vulnerabilities via
[GitHub private vulnerability reporting](https://github.com/K1LLLAGT/script-editor/security/advisories/new).

Do not open a public issue for security vulnerabilities.
