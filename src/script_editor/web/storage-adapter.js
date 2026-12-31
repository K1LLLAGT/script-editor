// Storage adapter: Termux server mode or standalone (IndexedDB) mode
"use strict";

const DB_NAME = "script-editor";
const DB_VERSION = 1;
const STORE_SCRIPTS = "scripts";
const STORE_BACKUPS = "backups";
const LS_DRAFT_PREFIX = "se_draft_";
const TOKEN_KEY = "script_editor_token";
const CRASH_DRAFT_PREFIX = "se_crash_";

export function saveCrashDraft(mode, name, content) {
    try {
        localStorage.setItem(CRASH_DRAFT_PREFIX + mode + ":" + name, content);
    } catch (_) {}
}

export function getCrashDraft(mode, name) {
    try {
        return localStorage.getItem(CRASH_DRAFT_PREFIX + mode + ":" + name);
    } catch (_) { return null; }
}

export function clearCrashDraft(mode, name) {
    try {
        localStorage.removeItem(CRASH_DRAFT_PREFIX + mode + ":" + name);
    } catch (_) {}
}

// ============================================================
// Mode detection
// ============================================================

function _isLoopback() {
    if (typeof window === "undefined") return false;
    const h = window.location.hostname;
    return h === "127.0.0.1" || h === "localhost" || h === "::1" || h === "[::1]";
}

export async function detectMode() {
    try {
        const resp = await fetch("./api/health", { cache: "no-store" });
        if (resp.ok) {
            const data = await resp.json();
            if (data.app === "script-editor") {
                return "termux";
            }
        }
    } catch (_) {
        // server not available
    }
    return _isLoopback() ? "stopped" : "standalone";
}

// ============================================================
// Termux Adapter
// ============================================================

class TermuxAdapter {
    constructor(token) {
        this._token = token;
    }

    _headers(extra) {
        return {
            "X-Script-Editor-Token": this._token,
            "Content-Type": "application/json",
            ...extra,
        };
    }

    async _fetch(url, opts) {
        const resp = await fetch(url, {
            headers: this._headers(),
            ...opts,
        });
        if (resp.status === 401) {
            throw new Error("Unauthorized: bad or missing token");
        }
        return resp;
    }

    async list() {
        const resp = await this._fetch("./api/list");
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "list failed");
        return data.scripts || [];
    }

    async read(name) {
        const resp = await this._fetch(`./api/read/${encodeURIComponent(name)}`);
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "read failed");
        return data;
    }

    async save(name, content, executable) {
        const body = { name, content };
        if (executable !== undefined) body.executable = !!executable;
        const resp = await this._fetch("./api/save", {
            method: "POST",
            body: JSON.stringify(body),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "save failed");
        return data;
    }

    async remove(name) {
        const resp = await this._fetch("./api/delete", {
            method: "POST",
            body: JSON.stringify({ name }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "delete failed");
        return data;
    }

    async listBackups(name) {
        const resp = await this._fetch(`./api/backups/${encodeURIComponent(name)}`);
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "list backups failed");
        return data.backups || [];
    }

    async restoreBackup(name, backupId) {
        const resp = await this._fetch("./api/restore-backup", {
            method: "POST",
            body: JSON.stringify({ name, backup_id: backupId }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "restore failed");
        return data;
    }

    async exportFile(name, dest, force = false) {
        const resp = await this._fetch("./api/export", {
            method: "POST",
            body: JSON.stringify({ name, dest: dest || "bin", force }),
        });
        const data = await resp.json();
        if (resp.status === 409) throw Object.assign(new Error(data.error || "File exists"), { code: 409 });
        if (!resp.ok) throw new Error(data.error || "export failed");
        return data;
    }

    async validate(name, content) {
        const resp = await this._fetch("./api/validate", {
            method: "POST",
            body: JSON.stringify({ name, content }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "validate failed");
        return data;
    }

    async run(name, timeout = 30, args = null) {
        const body = { name, confirm: true, timeout: timeout || 30 };
        if (args && args.length) body.args = args;
        const resp = await this._fetch("./api/run", {
            method: "POST",
            body: JSON.stringify(body),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "run failed");
        return data;
    }

    async searchFiles(q) {
        const resp = await this._fetch(`./api/search?q=${encodeURIComponent(q)}`);
        if (!resp.ok) throw new Error(`Search failed: ${resp.status}`);
        return resp.json();
    }

    async listTemplates() {
        try {
            const resp = await this._fetch("./templates.json");
            const data = await resp.json();
            return data.templates || [];
        } catch (_) {
            return [];
        }
    }

    async createNew(name, templateId) {
        const resp = await this._fetch("./api/new", {
            method: "POST",
            body: JSON.stringify({ name, template: templateId || null }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "create failed");
        return data;
    }

    async generateScript({ description, language = "auto", environment = "termux", details = "" }) {
        const resp = await this._fetch("./api/ai/generate", {
            method: "POST",
            body: JSON.stringify({ description, language, environment, details }),
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || "generation failed");
        return data;
    }
}

// ============================================================
// IndexedDB helpers
// ============================================================

function openDB() {
    return new Promise((resolve, reject) => {
        const req = indexedDB.open(DB_NAME, DB_VERSION);
        req.onupgradeneeded = (e) => {
            const db = e.target.result;
            if (!db.objectStoreNames.contains(STORE_SCRIPTS)) {
                db.createObjectStore(STORE_SCRIPTS, { keyPath: "name" });
            }
            if (!db.objectStoreNames.contains(STORE_BACKUPS)) {
                const bs = db.createObjectStore(STORE_BACKUPS, { keyPath: "id", autoIncrement: true });
                bs.createIndex("name", "name", { unique: false });
            }
        };
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
    });
}

function dbGet(db, store, key) {
    return new Promise((resolve, reject) => {
        const tx = db.transaction(store, "readonly");
        const req = tx.objectStore(store).get(key);
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
    });
}

function dbPut(db, store, value) {
    return new Promise((resolve, reject) => {
        const tx = db.transaction(store, "readwrite");
        const req = tx.objectStore(store).put(value);
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
    });
}

function dbDelete(db, store, key) {
    return new Promise((resolve, reject) => {
        const tx = db.transaction(store, "readwrite");
        const req = tx.objectStore(store).delete(key);
        req.onsuccess = () => resolve();
        req.onerror = () => reject(req.error);
    });
}

function dbGetAll(db, store) {
    return new Promise((resolve, reject) => {
        const tx = db.transaction(store, "readonly");
        const req = tx.objectStore(store).getAll();
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
    });
}

function dbGetAllByIndex(db, store, indexName, key) {
    return new Promise((resolve, reject) => {
        const tx = db.transaction(store, "readonly");
        const req = tx.objectStore(store).index(indexName).getAll(key);
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
    });
}

// ============================================================
// Standalone Adapter (IndexedDB)
// ============================================================

export class StandaloneAdapter {
    constructor() {
        this._db = null;
        this._templates = null;
    }

    async _getDB() {
        if (!this._db) {
            this._db = await openDB();
        }
        return this._db;
    }

    async list() {
        try {
            const db = await this._getDB();
            const all = await dbGetAll(db, STORE_SCRIPTS);
            return all.sort((a, b) => a.name.localeCompare(b.name)).map((s) => ({
                name: s.name,
                size: s.content ? s.content.length : 0,
                executable: s.executable || false,
                modified: s.modified || new Date().toISOString(),
            }));
        } catch (_) {
            // Fallback to localStorage
            const keys = [];
            for (let i = 0; i < localStorage.length; i++) {
                const k = localStorage.key(i);
                if (k && k.startsWith(LS_DRAFT_PREFIX)) {
                    keys.push(k.slice(LS_DRAFT_PREFIX.length));
                }
            }
            return keys.sort().map((n) => ({ name: n, size: 0, executable: false, modified: "" }));
        }
    }

    async read(name) {
        try {
            const db = await this._getDB();
            const rec = await dbGet(db, STORE_SCRIPTS, name);
            if (!rec) throw new Error(`${name}: not found`);
            return { name: rec.name, content: rec.content, executable: rec.executable || false };
        } catch (e) {
            if (e.message && e.message.includes("not found")) throw e;
            const raw = localStorage.getItem(LS_DRAFT_PREFIX + name);
            if (raw === null) throw new Error(`${name}: not found`);
            return { name, content: raw, executable: false };
        }
    }

    async save(name, content, executable) {
        try {
            const db = await this._getDB();
            // Make backup first
            const existing = await dbGet(db, STORE_SCRIPTS, name);
            if (existing) {
                await dbPut(db, STORE_BACKUPS, {
                    name,
                    content: existing.content,
                    savedAt: new Date().toISOString(),
                });
            }
            await dbPut(db, STORE_SCRIPTS, {
                name,
                content,
                executable: !!executable,
                modified: new Date().toISOString(),
            });
        } catch (_) {
            localStorage.setItem(LS_DRAFT_PREFIX + name, content);
        }
        return { ok: true, name };
    }

    async remove(name) {
        try {
            const db = await this._getDB();
            await dbDelete(db, STORE_SCRIPTS, name);
        } catch (_) {
            localStorage.removeItem(LS_DRAFT_PREFIX + name);
        }
        return { ok: true };
    }

    async listBackups(name) {
        try {
            const db = await this._getDB();
            const all = await dbGetAllByIndex(db, STORE_BACKUPS, "name", name);
            return all.map((b) => b.savedAt || String(b.id));
        } catch (_) {
            return [];
        }
    }

    async restoreBackup(name, backupId) {
        try {
            const db = await this._getDB();
            const all = await dbGetAllByIndex(db, STORE_BACKUPS, "name", name);
            const backup = all.find((b) => b.savedAt === backupId || String(b.id) === backupId);
            if (!backup) throw new Error("Backup not found");
            await this.save(name, backup.content, false);
            return { ok: true };
        } catch (e) {
            throw e;
        }
    }

    async exportFile(name, _dest) {
        const rec = await this.read(name);
        const blob = new Blob([rec.content], { type: "text/plain" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = name;
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 5000);
        return { ok: true };
    }

    async validate(name, content) {
        // Client-side only in standalone mode
        const { validateClient } = await import("./validator-client.js");
        const issues = validateClient(content, name);
        const hasErrors = issues.some((i) => i.severity === "error");
        return {
            ok: !hasErrors,
            language: _guessLang(name),
            issues: issues.map((i) => [i.severity, i.message]),
        };
    }

    async run(_name, _timeout) {
        throw new Error("Script execution is not available in standalone browser mode.");
    }

    async listTemplates() {
        if (this._templates) return this._templates;
        try {
            const resp = await fetch("./templates.json");
            if (resp.ok) {
                const data = await resp.json();
                this._templates = data.templates || [];
                return this._templates;
            }
        } catch (_) {}
        return [];
    }

    async createNew(name, templateId) {
        const existing = await this.list();
        if (existing.some((f) => f.name === name)) {
            throw new Error(`${name} already exists`);
        }
        let content = "";
        if (templateId) {
            const templates = await this.listTemplates();
            const t = templates.find((t) => t.id === templateId);
            if (t) content = t.content || "";
        }
        await this.save(name, content, false);
        return { ok: true, name };
    }
}

function _guessLang(filename) {
    const ext = (filename || "").split(".").pop().toLowerCase();
    if (ext === "sh" || ext === "bash") return "bash";
    if (ext === "py") return "python";
    if (ext === "js" || ext === "mjs") return "javascript";
    return "unknown";
}

// ============================================================
// Token management
// ============================================================

export function getStoredToken() {
    // Check URL hash first (#token=...)
    const hash = window.location.hash;
    if (hash.startsWith("#token=")) {
        const token = hash.slice(7);
        if (token) {
            sessionStorage.setItem(TOKEN_KEY, token);
            // Remove token from URL
            history.replaceState(null, "", window.location.pathname + window.location.search + "#");
            return token;
        }
    }
    return sessionStorage.getItem(TOKEN_KEY) || null;
}

export function setStoredToken(token) {
    sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearStoredToken() {
    sessionStorage.removeItem(TOKEN_KEY);
}

// ============================================================
// Factory
// ============================================================

export async function createAdapter() {
    const mode = await detectMode();
    if (mode === "stopped") {
        return { adapter: null, mode: "stopped" };
    }
    if (mode === "termux") {
        const token = getStoredToken();
        if (!token) {
            return { adapter: null, mode: "locked" };
        }
        // Verify token works
        try {
            const resp = await fetch("./api/session", {
                headers: { "X-Script-Editor-Token": token },
            });
            if (resp.status === 401) {
                return { adapter: null, mode: "locked" };
            }
            if (resp.ok) {
                return { adapter: new TermuxAdapter(token), mode: "termux" };
            }
        } catch (_) {}
        return { adapter: null, mode: "locked" };
    }
    return { adapter: new StandaloneAdapter(), mode: "standalone" };
}
