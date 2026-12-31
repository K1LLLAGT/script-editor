# Browser Modes

Script Editor operates in one of four browser-side modes, determined at startup
by `storage-adapter.js`.

## Mode Detection

```javascript
// storage-adapter.js
async function detectMode() {
    try {
        const resp = await fetch("./api/health", { cache: "no-store" });
        if (resp.ok && (await resp.json()).app === "script-editor") {
            return "termux";
        }
    } catch (_) {}
    return "standalone";
}
```

After detecting the base mode, `createAdapter()` checks for a valid token:

| Health probe | Token valid | Mode |
|-------------|------------|------|
| Reachable | Yes | `termux` |
| Reachable | No/missing | `locked` |
| Unreachable | — | `standalone` |

The `stopped` mode is a UI-only state triggered by the user clicking
"Use Standalone Mode" from the server-stopped screen.

## Termux Mode

The browser communicates with the local Python server via fetch requests with
`X-Script-Editor-Token` authentication.

**Available features:**
- Full file I/O (read, save, delete, list)
- Versioned backups
- Server-side syntax validation (`bash -n`, `compile()`, `node --check`)
- Script execution with output capture
- Export to `/sdcard` or `$PREFIX/bin`
- Template loading from server

## Session Locked Mode

The server is running but the browser has no valid token. This happens when:
- The browser was opened without a launch code.
- The session token was cleared from `sessionStorage`.
- The URL hash `#token=...` was not present on load.

The user can enter their token manually or restart `script-editor` to get a
fresh URL.

## Standalone Mode

No server is running (or not reachable). Files are stored in IndexedDB
(`"script-editor"` database) with a localStorage fallback for older browsers.

**Available features:**
- File I/O via IndexedDB
- Local file open (File System Access API or `<input type="file">` fallback)
- Local file save (Blob download)
- Client-side advisory validation (`validator-client.js`)
- Template loading from `./templates.json` (served by GitHub Pages or any
  static host)

**Not available in standalone mode:**
- Script execution (requires server)
- Server-side validation
- Export to `/sdcard` or `$PREFIX/bin`

## Service Worker and Offline

The service worker (`sw.js`) caches the app shell on first install. Subsequent
loads serve the shell from cache, so the UI works fully offline in standalone
mode. The service worker never intercepts `/api/*` or `/open` routes.

## Token Lifecycle

1. Server mints a one-time launch code (60s TTL).
2. `GET /open?code=<code>` redirects to `./#token=<session_token>`.
3. `app.js` reads `window.location.hash`, stores token in `sessionStorage`,
   removes it from the URL (`history.replaceState`).
4. Token is used for all API calls until the tab is closed or token is cleared.
5. `sessionStorage` is cleared when the browser tab closes (not persisted
   across sessions intentionally).
