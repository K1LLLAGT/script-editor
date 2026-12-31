// Script Editor - Main Application
// Copyright (c) 2026 K1LLLAGT - MIT License
"use strict";

import { createAdapter, getStoredToken, setStoredToken, clearStoredToken, StandaloneAdapter, saveCrashDraft, getCrashDraft, clearCrashDraft } from "./storage-adapter.js";
import { validateClient } from "./validator-client.js";
import { highlight, detectLang } from "./highlighter.js";
import { CommandPalette } from "./command-palette.js";

// ============================================================
// State
// ============================================================
let _adapter = null;
let _mode = null; // "termux" | "standalone" | "locked" | "stopped"
let _currentFile = null;
let _currentExec = false;
let _unsaved = false;
let _fontSize = 14;
let _templates = [];
let _selectedTemplate = null;
let _findMatches = [];
let _findIndex = 0;

// Tabs
let _openTabs = new Map(); // name -> { content, unsaved, execBit, scrollTop, selStart, selEnd }
let _activeTab = null;

// Highlight
let _highlightLang = null;
let _highlightRaf = null;

// AI Write — holds generated script to inject after new-file creation
let _pendingAiContent = null;

// File search
let _fileList = []; // cached full list from loadFileList

// Search mode
let _searchMode = false;

// ============================================================
// DOM references
// ============================================================
const $ = (id) => document.getElementById(id);

const elApp = $("app");
const elLoading = $("loading-overlay");
const elSessionLocked = $("session-locked");
const elServerStopped = $("server-stopped");
const elModeBadge = $("mode-badge");
const elUnsavedBadge = $("unsaved-badge");
const elFileList = $("file-list");
const elEditor = $("editor");
const elLineNumbers = $("line-numbers");
const elCurrentFileName = $("current-file-name");
const elOutputDrawer = $("output-drawer");
const elOutputContent = $("output-content");
const elOutputStatus = $("output-status");
const elValidationResults = $("validation-results");
const elFindBar = $("find-bar");
const elFindInput = $("find-input");
const elReplaceInput = $("replace-input");
const elStatusLang = $("status-lang");
const elStatusEol = $("status-eol");
const elStatusLines = $("status-lines");
const elStatusExec = $("status-exec");
const elStatusMode = $("status-mode");
const elFontSizeDisplay = $("font-size-display");
const elNewFileModal = $("new-file-modal");
const elNewFileNameInput = $("new-file-name-input");
const elTemplatePicker = $("template-picker");
const elTemplateGrid = $("template-grid");
const elConfirmDialog = $("confirm-dialog");
const elConfirmDialogTitle = $("confirm-dialog-title");
const elConfirmDialogBody = $("confirm-dialog-body");
const elConfirmOk = $("btn-confirm-ok");
const elToastContainer = $("toast-container");
const elTokenInput = $("token-input");
const elTokenError = $("token-error");
const elTabBar = $("tab-bar");
const elEditorHighlight = $("editor-highlight");
const elRunArgsBar = $("run-args-bar");
const elRunArgsInput = $("run-args-input");
const elFileSearchPanel = $("file-search-panel");
const elFileSearchInput = $("file-search-input");
const elFileSearchResults = $("file-search-results");

// ============================================================
// Init
// ============================================================
async function init() {
    showLoading(true);
    try {
        const { adapter, mode } = await createAdapter();
        _adapter = adapter;
        _mode = mode;
        applyMode(mode);
        if (mode === "termux" || mode === "standalone") {
            await loadFileList();
        }
    } catch (e) {
        showToast("Failed to initialize: " + e.message, "error");
    } finally {
        showLoading(false);
    }

    // Register service worker
    if ("serviceWorker" in navigator && window.isSecureContext) {
        navigator.serviceWorker.register("./sw.js").catch(() => {});
    }
}

function applyMode(mode) {
    elSessionLocked.classList.remove("visible");
    elServerStopped.classList.remove("visible");
    elApp.style.display = "";

    if (mode === "locked") {
        elApp.style.display = "none";
        elSessionLocked.classList.add("visible");
        elStatusMode.textContent = "Session Locked";
    } else if (mode === "stopped") {
        elApp.style.display = "none";
        elServerStopped.classList.add("visible");
        elStatusMode.textContent = "Server Stopped";
    } else if (mode === "termux") {
        elModeBadge.textContent = "Termux";
        elModeBadge.className = "";
        elStatusMode.textContent = "Termux Server";
    } else if (mode === "standalone") {
        elModeBadge.textContent = "Standalone";
        elModeBadge.classList.add("standalone");
        elStatusMode.textContent = "Standalone";
    }
}

// ============================================================
// File list
// ============================================================
async function loadFileList() {
    if (!_adapter) return;
    try {
        const files = await _adapter.list();
        _fileList = files; // cache for command palette
        renderFileList(files);
    } catch (e) {
        showToast("Failed to load files: " + e.message, "error");
    }
}

function renderFileList(files) {
    elFileList.innerHTML = "";
    if (!files.length) {
        const empty = document.createElement("div");
        empty.className = "file-item text-muted";
        empty.style.cursor = "default";
        empty.textContent = "No scripts yet";
        elFileList.appendChild(empty);
        return;
    }
    for (const f of files) {
        const item = document.createElement("div");
        item.className = "file-item";
        item.setAttribute("role", "option");
        item.setAttribute("aria-selected", "false");
        item.dataset.name = f.name;
        if (_currentFile === f.name) {
            item.classList.add("active");
            item.setAttribute("aria-selected", "true");
        }

        const icon = document.createElement("span");
        icon.className = "file-item-icon";
        icon.textContent = _fileIcon(f.name);

        const name = document.createElement("span");
        name.className = "file-item-name";
        name.textContent = f.name;

        item.appendChild(icon);
        item.appendChild(name);

        if (f.executable) {
            const ex = document.createElement("span");
            ex.className = "file-item-exec";
            ex.textContent = "+x";
            item.appendChild(ex);
        }

        item.addEventListener("click", () => { openFile(f.name); closeSidebar(); });
        elFileList.appendChild(item);
    }
}

function _fileIcon(name) {
    const ext = name.split(".").pop().toLowerCase();
    if (ext === "sh" || ext === "bash") return "\u{1F41A}";
    if (ext === "py") return "\u{1F40D}";
    if (ext === "js" || ext === "mjs") return "\u{1F7E1}";
    return "\u{1F4C4}";
}

// ============================================================
// Open / save files
// ============================================================
function addTab(name) {
    if (_openTabs.has(name)) return;
    _openTabs.set(name, {
        content: elEditor.value,
        unsaved: _unsaved,
        execBit: _currentExec,
        scrollTop: 0,
        selStart: 0,
        selEnd: 0,
    });
    renderTabBar();
}

function saveTabState() {
    if (_activeTab && _openTabs.has(_activeTab)) {
        _openTabs.set(_activeTab, {
            content: elEditor.value,
            unsaved: _unsaved,
            execBit: _currentExec,
            scrollTop: elEditor.scrollTop,
            selStart: elEditor.selectionStart,
            selEnd: elEditor.selectionEnd,
        });
    }
}

function switchToTab(name) {
    saveTabState();
    _activeTab = name;
    _currentFile = name;
    const tab = _openTabs.get(name);
    if (tab) {
        elEditor.value = tab.content;
        _unsaved = tab.unsaved;
        _currentExec = tab.execBit;
        elUnsavedBadge.classList.toggle('visible', _unsaved);
        setTimeout(() => {
            elEditor.scrollTop = tab.scrollTop || 0;
            elEditor.setSelectionRange(tab.selStart || 0, tab.selEnd || 0);
        }, 0);
    }
    elCurrentFileName.textContent = name;
    _highlightLang = detectLang(name);
    scheduleHighlight();
    updateStatus();
    updateLineNumbers();
    updateActiveFile(name);
    renderTabBar();
    elStatusExec.textContent = _currentExec ? '+x' : '-x';
}

function closeTab(name) {
    _openTabs.delete(name);
    if (_activeTab === name) {
        // Switch to nearest remaining tab
        const remaining = [..._openTabs.keys()];
        if (remaining.length) {
            // prefer the tab that was to the left
            switchToTab(remaining[remaining.length - 1]);
        } else {
            _activeTab = null;
            _currentFile = null;
            elEditor.value = '';
            elCurrentFileName.textContent = 'No file open';
            _highlightLang = null;
            if (elEditorHighlight) elEditorHighlight.innerHTML = '';
            setUnsaved(false);
            updateStatus();
            updateLineNumbers();
            updateActiveFile(null);
        }
    }
    renderTabBar();
}

function renderTabBar() {
    if (!elTabBar) return;
    elTabBar.innerHTML = '';
    for (const [name, tab] of _openTabs) {
        const el = document.createElement('div');
        el.className = 'tab' + (name === _activeTab ? ' active' : '') + (tab.unsaved ? ' unsaved' : '');
        el.setAttribute('role', 'tab');
        el.setAttribute('aria-selected', name === _activeTab ? 'true' : 'false');
        el.dataset.name = name;

        const nameEl = document.createElement('span');
        nameEl.className = 'tab-name';
        nameEl.textContent = name;

        const closeEl = document.createElement('button');
        closeEl.className = 'tab-close';
        closeEl.setAttribute('aria-label', `Close ${name}`);
        closeEl.textContent = '\u00D7'; // ×
        closeEl.addEventListener('click', (e) => {
            e.stopPropagation();
            if (tab.unsaved) {
                confirm_dialog('Close Tab', `"${name}" has unsaved changes. Close anyway?`, 'Close')
                    .then(ok => { if (ok) closeTab(name); });
            } else {
                closeTab(name);
            }
        });

        el.appendChild(nameEl);
        el.appendChild(closeEl);
        el.addEventListener('click', () => switchToTab(name));
        elTabBar.appendChild(el);
    }
}

async function openFile(name) {
    // If file is already open in a tab, just switch to it
    if (_openTabs.has(name)) {
        switchToTab(name);
        return;
    }

    if (_unsaved && _activeTab) {
        const ok = await confirm_dialog(
            "Unsaved Changes",
            `You have unsaved changes in "${_activeTab}". Discard them?`,
            "Discard"
        );
        if (!ok) return;
    }
    try {
        const data = await _adapter.read(name);
        _currentExec = data.executable || false;
        const draft = getCrashDraft(_mode, name);
        let content = data.content;
        let isUnsaved = false;
        if (draft !== null && draft !== data.content) {
            const restoreDraft = await confirm_dialog(
                "Unsaved Draft Found",
                `An unsaved draft was found for "${name}" from the last session. Restore it?`,
                "Restore"
            );
            if (restoreDraft) {
                content = draft;
                isUnsaved = true;
            } else {
                clearCrashDraft(_mode, name);
            }
        }
        _openTabs.set(name, {
            content,
            unsaved: isUnsaved,
            execBit: _currentExec,
            scrollTop: 0,
            selStart: 0,
            selEnd: 0,
        });
        switchToTab(name);
        hideValidation();
        closeOutput();
    } catch (e) {
        showToast("Failed to open: " + e.message, "error");
    }
}

async function saveFile() {
    if (!_currentFile || !_adapter) return;
    try {
        await _adapter.save(_currentFile, elEditor.value, undefined);
        setUnsaved(false);
        clearCrashDraft(_mode, _currentFile);
        showToast("Saved " + _currentFile, "success");
        await loadFileList();
    } catch (e) {
        showToast("Save failed: " + e.message, "error");
    }
}

function setUnsaved(val) {
    _unsaved = val;
    elUnsavedBadge.classList.toggle("visible", val);
    // Update tab unsaved state
    if (_activeTab && _openTabs.has(_activeTab)) {
        const tab = _openTabs.get(_activeTab);
        tab.unsaved = val;
        renderTabBar();
    }
}

function updateActiveFile(name) {
    for (const item of elFileList.querySelectorAll(".file-item")) {
        const active = item.dataset.name === name;
        item.classList.toggle("active", active);
        item.setAttribute("aria-selected", String(active));
    }
}

// ============================================================
// Editor events
// ============================================================
elEditor.addEventListener("input", () => {
    setUnsaved(true);
    updateStatus();
    updateLineNumbers();
    if (_currentFile) saveCrashDraft(_mode, _currentFile, elEditor.value);
    scheduleHighlight();
});

elEditor.addEventListener("scroll", () => {
    syncLineNumberScroll();
    if (elEditorHighlight) {
        elEditorHighlight.scrollTop = elEditor.scrollTop;
        elEditorHighlight.scrollLeft = elEditor.scrollLeft;
    }
});

elEditor.addEventListener("keydown", (e) => {
    // Tab -> spaces
    if (e.key === "Tab" && !e.shiftKey) {
        e.preventDefault();
        const start = elEditor.selectionStart;
        const end = elEditor.selectionEnd;
        const val = elEditor.value;
        elEditor.value = val.slice(0, start) + "    " + val.slice(end);
        elEditor.selectionStart = elEditor.selectionEnd = start + 4;
        setUnsaved(true);
        updateLineNumbers();
    }
    // Ctrl+S -> save
    if ((e.ctrlKey || e.metaKey) && e.key === "s") {
        e.preventDefault();
        saveFile();
    }
    // Ctrl+F -> find
    if ((e.ctrlKey || e.metaKey) && e.key === "f") {
        e.preventDefault();
        openFindBar();
    }
    // Escape -> close find bar
    if (e.key === "Escape") {
        closeFindBar();
    }
});

function updateLineNumbers() {
    const lines = elEditor.value.split("\n").length;
    const nums = [];
    for (let i = 1; i <= lines; i++) {
        nums.push(i);
    }
    elLineNumbers.textContent = nums.join("\n");
}

function syncLineNumberScroll() {
    elLineNumbers.scrollTop = elEditor.scrollTop;
}

function scheduleHighlight() {
    if (_highlightRaf) cancelAnimationFrame(_highlightRaf);
    _highlightRaf = requestAnimationFrame(() => {
        if (elEditorHighlight && _highlightLang) {
            elEditorHighlight.innerHTML = highlight(elEditor.value, _highlightLang);
        } else if (elEditorHighlight) {
            elEditorHighlight.innerHTML = '';
        }
    });
}

function debounce(fn, ms) {
    let t;
    return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

function parseShellArgs(str) {
    const args = [];
    let current = '';
    let inSingle = false;
    let inDouble = false;
    for (let i = 0; i < str.length; i++) {
        const ch = str[i];
        if (ch === "'" && !inDouble) {
            inSingle = !inSingle;
        } else if (ch === '"' && !inSingle) {
            inDouble = !inDouble;
        } else if (ch === ' ' && !inSingle && !inDouble) {
            if (current) { args.push(current); current = ''; }
        } else {
            current += ch;
        }
    }
    if (current) args.push(current);
    return args;
}

function updateStatus() {
    const content = elEditor.value;
    const lines = content.split("\n").length;
    const eol = content.includes("\r\n") ? "CRLF" : "LF";
    const lang = _currentFile ? _guessLang(_currentFile) : "-";
    elStatusLang.textContent = lang;
    elStatusEol.textContent = eol;
    elStatusLines.textContent = `${lines} line${lines !== 1 ? "s" : ""}`;
}

function _guessLang(filename) {
    const ext = (filename || "").split(".").pop().toLowerCase();
    if (ext === "sh" || ext === "bash") return "Bash";
    if (ext === "py") return "Python";
    if (ext === "js" || ext === "mjs") return "JavaScript";
    return "Text";
}

// ============================================================
// Find / Replace
// ============================================================
function openFindBar() {
    elFindBar.classList.add("visible");
    elFindInput.focus();
}

function closeFindBar() {
    elFindBar.classList.remove("visible");
    _findMatches = [];
    _findIndex = 0;
}

function doFind(direction) {
    const needle = elFindInput.value;
    if (!needle) return;
    const haystack = elEditor.value;
    _findMatches = [];
    let idx = 0;
    while ((idx = haystack.indexOf(needle, idx)) !== -1) {
        _findMatches.push(idx);
        idx += needle.length;
    }
    if (!_findMatches.length) {
        showToast("Not found", "warning");
        return;
    }
    if (direction === "next") {
        _findIndex = (_findIndex + 1) % _findMatches.length;
    } else {
        _findIndex = (_findIndex - 1 + _findMatches.length) % _findMatches.length;
    }
    const pos = _findMatches[_findIndex];
    elEditor.focus();
    elEditor.setSelectionRange(pos, pos + needle.length);
    // Scroll into view
    const linesBefore = elEditor.value.slice(0, pos).split("\n").length - 1;
    const lineHeight = parseFloat(getComputedStyle(elEditor).lineHeight);
    elEditor.scrollTop = linesBefore * lineHeight - elEditor.clientHeight / 2;
}

function doReplace(all) {
    const needle = elFindInput.value;
    const replacement = elReplaceInput.value;
    if (!needle) return;
    if (all) {
        elEditor.value = elEditor.value.split(needle).join(replacement);
        setUnsaved(true);
        updateLineNumbers();
        updateStatus();
        showToast("Replaced all occurrences", "success");
    } else {
        const pos = elEditor.selectionStart;
        const sel = elEditor.value.slice(elEditor.selectionStart, elEditor.selectionEnd);
        if (sel === needle) {
            elEditor.value = elEditor.value.slice(0, pos) + replacement + elEditor.value.slice(pos + needle.length);
            elEditor.setSelectionRange(pos, pos + replacement.length);
            setUnsaved(true);
            updateLineNumbers();
            updateStatus();
        } else {
            doFind("next");
        }
    }
}

$("btn-find-next").addEventListener("click", () => doFind("next"));
$("btn-find-prev").addEventListener("click", () => doFind("prev"));
$("btn-replace-one").addEventListener("click", () => doReplace(false));
$("btn-replace-all").addEventListener("click", () => doReplace(true));
$("btn-find-close").addEventListener("click", closeFindBar);
$("btn-find").addEventListener("click", openFindBar);

// ============================================================
// Mobile menu
// ============================================================
const elBtnMenu = $("btn-menu");
const elSidebar = $("sidebar");
const elSidebarBackdrop = $("sidebar-backdrop");

if (elBtnMenu) {
    elBtnMenu.addEventListener("click", () => {
        elSidebar.classList.toggle("open");
        elSidebarBackdrop.classList.toggle("visible");
    });
}

if (elSidebarBackdrop) {
    elSidebarBackdrop.addEventListener("click", () => {
        elSidebar.classList.remove("open");
        elSidebarBackdrop.classList.remove("visible");
    });
}

function closeSidebar() {
    if (elSidebar) elSidebar.classList.remove("open");
    if (elSidebarBackdrop) elSidebarBackdrop.classList.remove("visible");
}

// ============================================================
// Toolbar buttons
// ============================================================
$("btn-save").addEventListener("click", saveFile);

$("btn-refresh-list").addEventListener("click", loadFileList);

// Run with arguments bar
$("btn-run-args-toggle").addEventListener("click", () => {
    elRunArgsBar.classList.toggle("hidden");
    if (!elRunArgsBar.classList.contains("hidden")) {
        elRunArgsInput.focus();
    }
});

$("btn-run-args-close").addEventListener("click", () => {
    elRunArgsBar.classList.add("hidden");
});

$("btn-run-with-args").addEventListener("click", async () => {
    if (!_currentFile || !_adapter) return;
    const rawArgs = elRunArgsInput.value.trim();
    const args = rawArgs ? parseShellArgs(rawArgs) : [];
    elRunArgsBar.classList.add("hidden");
    try {
        await _adapter.save(_currentFile, elEditor.value, false);
        setUnsaved(false);
        showToast("Running...", "");
        const result = await _adapter.run(_currentFile, 30, args);
        showOutput(result);
    } catch (e) {
        showToast("Run failed: " + e.message, "error");
    }
});

// Search in files toggle
$("btn-search-files").addEventListener("click", () => {
    _searchMode = !_searchMode;
    elFileList.classList.toggle("hidden", _searchMode);
    elFileSearchPanel.classList.toggle("hidden", !_searchMode);
    if (_searchMode) {
        elFileSearchInput.focus();
        elFileSearchInput.value = '';
        elFileSearchResults.innerHTML = '';
    }
});

elFileSearchInput.addEventListener("input", debounce(async () => {
    const q = elFileSearchInput.value.trim();
    if (!q) { elFileSearchResults.innerHTML = ''; return; }
    if (_mode !== "termux" || !_adapter) {
        elFileSearchResults.innerHTML = '<div class="search-no-results">Search requires Termux mode</div>';
        return;
    }
    try {
        const data = await _adapter.searchFiles(q);
        renderSearchResults(data.results, q);
    } catch (e) {
        elFileSearchResults.innerHTML = `<div class="search-no-results">${e.message}</div>`;
    }
}, 300));

function renderSearchResults(results, q) {
    elFileSearchResults.innerHTML = '';
    if (!results || !results.length) {
        const empty = document.createElement('div');
        empty.className = 'search-no-results';
        empty.textContent = 'No matches found';
        elFileSearchResults.appendChild(empty);
        return;
    }
    for (const file of results) {
        const fileEl = document.createElement('div');
        fileEl.className = 'search-result-file';
        fileEl.textContent = file.name;
        fileEl.addEventListener('click', () => {
            openFile(file.name);
            _searchMode = false;
            elFileList.classList.remove("hidden");
            elFileSearchPanel.classList.add("hidden");
        });
        elFileSearchResults.appendChild(fileEl);

        for (const match of file.matches) {
            const matchEl = document.createElement('div');
            matchEl.className = 'search-result-match';
            const lineNum = document.createElement('span');
            lineNum.className = 'search-result-linenum';
            lineNum.textContent = match.line;
            const text = document.createElement('span');
            text.className = 'search-result-text';
            text.textContent = match.text.trim();
            matchEl.appendChild(lineNum);
            matchEl.appendChild(text);
            matchEl.addEventListener('click', () => {
                openFile(file.name).then(() => {
                    // Scroll to the matched line
                    const lines = elEditor.value.split('\n');
                    let charPos = 0;
                    for (let i = 0; i < match.line - 1 && i < lines.length; i++) {
                        charPos += lines[i].length + 1;
                    }
                    elEditor.setSelectionRange(charPos, charPos + (lines[match.line - 1] || '').length);
                    const lineHeight = parseFloat(getComputedStyle(elEditor).lineHeight);
                    elEditor.scrollTop = (match.line - 1) * lineHeight - elEditor.clientHeight / 3;
                });
                _searchMode = false;
                elFileList.classList.remove("hidden");
                elFileSearchPanel.classList.add("hidden");
            });
            elFileSearchResults.appendChild(matchEl);
        }
    }
}

$("btn-delete").addEventListener("click", async () => {
    if (!_currentFile || !_adapter) return;
    const ok = await confirm_dialog(
        "Delete Script",
        `Delete "${_currentFile}"? A backup will be made.`,
        "Delete"
    );
    if (!ok) return;
    try {
        const deletedName = _currentFile;
        await _adapter.remove(deletedName);
        // Close the tab for the deleted file
        _openTabs.delete(deletedName);
        _currentFile = null;
        _activeTab = null;
        elEditor.value = "";
        elCurrentFileName.textContent = "No file open";
        _highlightLang = null;
        if (elEditorHighlight) elEditorHighlight.innerHTML = '';
        setUnsaved(false);
        updateStatus();
        updateLineNumbers();
        hideValidation();
        closeOutput();
        renderTabBar();
        await loadFileList();
        showToast("Deleted", "success");
    } catch (e) {
        showToast("Delete failed: " + e.message, "error");
    }
});

$("btn-run").addEventListener("click", async () => {
    if (!_currentFile || !_adapter) return;
    const ok = await confirm_dialog(
        "Run Script",
        `Run "${_currentFile}"? This will execute the script on the server.`,
        "Run"
    );
    if (!ok) return;
    try {
        // Save first
        await _adapter.save(_currentFile, elEditor.value, false);
        setUnsaved(false);
        showToast("Running...", "");
        const result = await _adapter.run(_currentFile, 30);
        showOutput(result);
    } catch (e) {
        showToast("Run failed: " + e.message, "error");
    }
});

$("btn-validate").addEventListener("click", async () => {
    if (!_currentFile) return;
    const content = elEditor.value;
    try {
        let result;
        if (_adapter && _mode === "termux") {
            result = await _adapter.validate(_currentFile, content);
        } else {
            const issues = validateClient(content, _currentFile);
            const hasError = issues.some((i) => i.severity === "error");
            result = {
                ok: !hasError,
                language: _guessLang(_currentFile).toLowerCase(),
                issues: issues.map((i) => [i.severity, i.message]),
            };
        }
        showValidation(result);
    } catch (e) {
        showToast("Validation failed: " + e.message, "error");
    }
});

$("btn-template").addEventListener("click", openTemplatePicker);

$("btn-toggle-theme").addEventListener("click", () => {
    document.documentElement.classList.toggle("dark");
    document.documentElement.classList.toggle("light");
});

// Exec toggle
$("btn-exec-toggle").addEventListener("click", async () => {
    if (!_currentFile || !_adapter) return;
    try {
        _currentExec = !_currentExec;
        await _adapter.save(_currentFile, elEditor.value, _currentExec);
        setUnsaved(false);
        clearCrashDraft(_mode, _currentFile);
        elStatusExec.textContent = _currentExec ? "+x" : "-x";
        showToast(_currentExec ? "Marked executable" : "Cleared executable", "success");
        await loadFileList();
    } catch (e) {
        _currentExec = !_currentExec; // revert
        showToast("Toggle exec failed: " + e.message, "error");
    }
});

// Backups button
$("btn-backups").addEventListener("click", async () => {
    if (!_currentFile || !_adapter) return;
    const elBackupsModal = $("backups-modal");
    const elBackupsList = $("backups-list");
    elBackupsList.innerHTML = "";
    try {
        const backups = await _adapter.listBackups(_currentFile);
        if (!backups.length) {
            elBackupsList.textContent = "No backups found.";
        } else {
            for (const bid of backups) {
                const row = document.createElement("div");
                row.className = "backup-row";
                const label = document.createElement("span");
                label.className = "backup-label text-mono";
                label.textContent = bid;
                const btn = document.createElement("button");
                btn.className = "btn-sm";
                btn.textContent = "Restore";
                btn.addEventListener("click", async () => {
                    const ok = await confirm_dialog("Restore Backup", `Restore backup "${bid}" for "${_currentFile}"?`, "Restore");
                    if (!ok) return;
                    try {
                        await _adapter.restoreBackup(_currentFile, bid);
                        elBackupsModal.classList.add("hidden");
                        await openFile(_currentFile);
                        showToast("Backup restored", "success");
                    } catch (e) {
                        showToast("Restore failed: " + e.message, "error");
                    }
                });
                row.appendChild(label);
                row.appendChild(btn);
                elBackupsList.appendChild(row);
            }
        }
        elBackupsModal.classList.remove("hidden");
    } catch (e) {
        showToast("Failed to list backups: " + e.message, "error");
    }
});

$("btn-backups-close").addEventListener("click", () => {
    $("backups-modal").classList.add("hidden");
});

// ============================================================
// AI Write
// ============================================================
let _aiLastScript = "";

function _aiShowSection(id) {
    for (const s of ["ai-write-form-section", "ai-write-result-section", "ai-write-loading-section"]) {
        $s(s, s === id);
    }
}

function $s(id, visible) {
    $(id).classList.toggle("hidden", !visible);
}

$("btn-ai-write").addEventListener("click", () => {
    _aiShowSection("ai-write-form-section");
    $s("btn-ai-use", false);
    $s("btn-ai-generate", true);
    $("ai-desc-input").value = "";
    $("ai-details-input").value = "";
    $("ai-write-modal").classList.remove("hidden");
    setTimeout(() => $("ai-desc-input").focus(), 50);
});

$("btn-ai-cancel").addEventListener("click", () => {
    $("ai-write-modal").classList.add("hidden");
});

$("ai-write-modal").addEventListener("click", (e) => {
    if (e.target === $("ai-write-modal")) $("ai-write-modal").classList.add("hidden");
});

async function _runAiGenerate() {
    const description = $("ai-desc-input").value.trim();
    if (!description) {
        $("ai-desc-input").focus();
        showToast("Please describe what the script should do.", "error");
        return;
    }
    if (!_adapter || !_adapter.generateScript) {
        showToast("AI Write requires Termux server mode with ANTHROPIC_API_KEY set.", "error");
        return;
    }
    _aiShowSection("ai-write-loading-section");
    $s("btn-ai-generate", false);
    $s("btn-ai-use", false);
    try {
        const result = await _adapter.generateScript({
            description,
            language:    $("ai-lang-select").value,
            environment: $("ai-env-select").value,
            details:     $("ai-details-input").value.trim(),
        });
        _aiLastScript = result.script || "";
        $("ai-result-pre").textContent = _aiLastScript;
        _aiShowSection("ai-write-result-section");
        $s("btn-ai-use", true);
        $s("btn-ai-generate", false);
    } catch (e) {
        _aiShowSection("ai-write-form-section");
        $s("btn-ai-generate", true);
        showToast("AI generation failed: " + e.message, "error");
    }
}

$("btn-ai-generate").addEventListener("click", _runAiGenerate);

$("btn-ai-regenerate").addEventListener("click", () => {
    _aiShowSection("ai-write-form-section");
    $s("btn-ai-use", false);
    $s("btn-ai-generate", true);
});

$("btn-ai-copy").addEventListener("click", () => {
    if (!_aiLastScript) return;
    navigator.clipboard.writeText(_aiLastScript).then(() => {
        showToast("Script copied to clipboard.", "success");
    }).catch(() => {
        showToast("Copy failed — select the code and copy manually.", "error");
    });
});

$("btn-ai-use").addEventListener("click", () => {
    if (!_aiLastScript) return;
    $("ai-write-modal").classList.add("hidden");
    // Infer filename from first shebang line if no file is open
    if (!_currentFile) {
        const shebang = (_aiLastScript.match(/^#!.*?(bash|python3?|node)\b/) || [])[1] || "sh";
        const extMap = { bash: "sh", python3: "py", python: "py", node: "js" };
        const suggestedName = "ai-script." + (extMap[shebang] || "sh");
        // Open the new-file dialog pre-filled
        $("new-file-name-input").value = suggestedName;
        $("new-file-modal").classList.remove("hidden");
        // After the user creates the file, the editor will be populated via open.
        // Store the AI script so we can inject it once the file is created.
        _pendingAiContent = _aiLastScript;
        return;
    }
    elEditor.value = _aiLastScript;
    setUnsaved(true);
    scheduleHighlight();
    updateLineNumbers();
    updateStatus();
    showToast("Script inserted into editor.", "success");
});

$("ai-desc-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        _runAiGenerate();
    }
});

// Export button
$("btn-export").addEventListener("click", () => {
    if (!_currentFile) return;
    $("export-modal").classList.remove("hidden");
});

$("btn-export-cancel").addEventListener("click", () => {
    $("export-modal").classList.add("hidden");
});

$("btn-export-confirm").addEventListener("click", async () => {
    if (!_currentFile || !_adapter) return;
    const dest = document.querySelector('input[name="export-dest"]:checked');
    const force = $("export-force").checked;
    $("export-modal").classList.add("hidden");
    try {
        const result = await _adapter.exportFile(_currentFile, dest ? dest.value : "bin", force);
        showToast("Exported to " + (result.path || dest.value), "success");
    } catch (e) {
        if (e.code === 409) {
            const ok = await confirm_dialog("File Exists", e.message + ". Overwrite?", "Overwrite");
            if (ok) {
                try {
                    const result = await _adapter.exportFile(_currentFile, dest ? dest.value : "bin", true);
                    showToast("Exported to " + (result.path || dest.value), "success");
                } catch (e2) {
                    showToast("Export failed: " + e2.message, "error");
                }
            }
        } else {
            showToast("Export failed: " + e.message, "error");
        }
    }
});

$("btn-font-up").addEventListener("click", () => {
    _fontSize = Math.min(_fontSize + 1, 24);
    applyFontSize();
});

$("btn-font-down").addEventListener("click", () => {
    _fontSize = Math.max(_fontSize - 1, 10);
    applyFontSize();
});

function applyFontSize() {
    elEditor.style.fontSize = _fontSize + "px";
    elLineNumbers.style.fontSize = _fontSize + "px";
    if (elEditorHighlight) elEditorHighlight.style.fontSize = _fontSize + "px";
    elFontSizeDisplay.textContent = String(_fontSize);
    updateLineNumbers();
}

// Output close
$("btn-output-close").addEventListener("click", closeOutput);

function showOutput(result) {
    elOutputDrawer.classList.add("open");
    elOutputContent.textContent = "";

    if (result.stdout) {
        const stdoutEl = document.createElement("div");
        stdoutEl.className = "stdout";
        stdoutEl.textContent = result.stdout;
        elOutputContent.appendChild(stdoutEl);
    }
    if (result.stderr) {
        const stderrEl = document.createElement("div");
        stderrEl.className = "stderr";
        stderrEl.textContent = result.stderr;
        elOutputContent.appendChild(stderrEl);
    }
    if (result.truncated) {
        const notice = document.createElement("div");
        notice.className = "truncated-notice";
        notice.textContent = "[Output truncated]";
        elOutputContent.appendChild(notice);
    }
    if (!result.stdout && !result.stderr) {
        const empty = document.createElement("div");
        empty.className = "text-muted";
        empty.textContent = "(no output)";
        elOutputContent.appendChild(empty);
    }

    elOutputStatus.textContent = result.ok ? "Exit 0" : `Exit ${result.returncode}`;
    elOutputStatus.className = result.ok ? "ok" : "fail";
}

function closeOutput() {
    elOutputDrawer.classList.remove("open");
}

function showValidation(result) {
    elValidationResults.innerHTML = "";
    elValidationResults.classList.add("visible");
    if (result.ok && (!result.issues || !result.issues.length)) {
        const ok = document.createElement("div");
        ok.className = "validation-item";
        ok.style.color = "var(--color-success)";
        ok.textContent = "No issues found";
        elValidationResults.appendChild(ok);
        return;
    }
    for (const [sev, msg] of (result.issues || [])) {
        const item = document.createElement("div");
        item.className = "validation-item";
        const badge = document.createElement("span");
        badge.className = "severity " + (sev || "info");
        badge.textContent = sev || "info";
        const text = document.createElement("span");
        text.textContent = msg;
        item.appendChild(badge);
        item.appendChild(text);
        elValidationResults.appendChild(item);
    }
}

function hideValidation() {
    elValidationResults.classList.remove("visible");
    elValidationResults.innerHTML = "";
}

// ============================================================
// New file
// ============================================================
$("btn-new-file").addEventListener("click", () => {
    elNewFileNameInput.value = "";
    elNewFileModal.classList.remove("hidden");
    elNewFileNameInput.focus();
});

$("btn-new-cancel").addEventListener("click", () => {
    elNewFileModal.classList.add("hidden");
});

$("btn-new-confirm").addEventListener("click", createNewFile);

elNewFileNameInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") createNewFile();
    if (e.key === "Escape") elNewFileModal.classList.add("hidden");
});

async function createNewFile() {
    const name = elNewFileNameInput.value.trim();
    if (!name) return;
    elNewFileModal.classList.add("hidden");
    const aiContent = _pendingAiContent;
    _pendingAiContent = null;
    try {
        await _adapter.createNew(name, null);
        await loadFileList();
        await openFile(name);
        if (aiContent) {
            elEditor.value = aiContent;
            setUnsaved(true);
            scheduleHighlight();
            updateLineNumbers();
            updateStatus();
            showToast("Created " + name + " with AI-generated script.", "success");
        } else {
            showToast("Created " + name, "success");
        }
    } catch (e) {
        showToast("Failed to create: " + e.message, "error");
    }
}

// ============================================================
// Open / Save local (file picker)
// ============================================================
$("btn-open-local").addEventListener("click", async () => {
    if ("showOpenFilePicker" in window) {
        try {
            const [handle] = await window.showOpenFilePicker({ multiple: false });
            const file = await handle.getFile();
            const content = await file.text();
            const name = file.name;
            if (_adapter && _mode !== "stopped") {
                await _adapter.save(name, content, false);
                await loadFileList();
                await openFile(name);
            } else {
                _currentFile = name;
                elEditor.value = content;
                elCurrentFileName.textContent = name;
                setUnsaved(false);
                updateStatus();
                updateLineNumbers();
            }
        } catch (e) {
            if (e.name !== "AbortError") {
                showToast("Open failed: " + e.message, "error");
            }
        }
    } else {
        // Fallback: file input
        const input = document.createElement("input");
        input.type = "file";
        input.accept = ".sh,.bash,.py,.js,.mjs,.txt";
        input.onchange = async () => {
            const file = input.files[0];
            if (!file) return;
            const content = await file.text();
            _currentFile = file.name;
            elEditor.value = content;
            elCurrentFileName.textContent = file.name;
            setUnsaved(true);
            updateStatus();
            updateLineNumbers();
        };
        input.click();
    }
});

$("btn-save-local").addEventListener("click", () => {
    if (!_currentFile) return;
    const blob = new Blob([elEditor.value], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = _currentFile;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
});

// ============================================================
// Template picker
// ============================================================
async function openTemplatePicker() {
    _templates = [];
    _selectedTemplate = null;
    elTemplateGrid.innerHTML = "";
    if (_adapter) {
        try {
            _templates = await _adapter.listTemplates();
        } catch (_) {}
    }
    if (!_templates.length) {
        const msg = document.createElement("div");
        msg.className = "text-muted";
        msg.style.gridColumn = "1/-1";
        msg.textContent = "No templates found.";
        elTemplateGrid.appendChild(msg);
    } else {
        for (const t of _templates) {
            const card = document.createElement("button");
            card.className = "template-card";
            card.dataset.id = t.id;
            const nameEl = document.createElement("div");
            nameEl.className = "template-card-name";
            nameEl.textContent = t.name;
            const langEl = document.createElement("div");
            langEl.className = "template-card-lang";
            langEl.textContent = t.language;
            const descEl = document.createElement("div");
            descEl.className = "template-card-desc";
            descEl.textContent = t.description || "";
            card.appendChild(nameEl);
            card.appendChild(langEl);
            card.appendChild(descEl);
            card.addEventListener("click", () => {
                for (const c of elTemplateGrid.querySelectorAll(".template-card")) {
                    c.classList.remove("selected");
                }
                card.classList.add("selected");
                _selectedTemplate = t;
            });
            elTemplateGrid.appendChild(card);
        }
    }
    elTemplatePicker.classList.remove("hidden");
}

$("btn-template-cancel").addEventListener("click", () => {
    elTemplatePicker.classList.add("hidden");
});

$("btn-template-confirm").addEventListener("click", () => {
    if (!_selectedTemplate) {
        elTemplatePicker.classList.add("hidden");
        return;
    }
    elEditor.value = _selectedTemplate.content || "";
    setUnsaved(true);
    updateLineNumbers();
    updateStatus();
    elTemplatePicker.classList.add("hidden");
    showToast("Template inserted", "success");
});

// ============================================================
// Confirmation dialog
// ============================================================
let _confirmResolve = null;

function confirm_dialog(title, body, okLabel) {
    return new Promise((resolve) => {
        elConfirmDialogTitle.textContent = title;
        elConfirmDialogBody.textContent = body;
        elConfirmOk.textContent = okLabel || "Confirm";
        _confirmResolve = resolve;
        elConfirmDialog.classList.remove("hidden");
    });
}

$("btn-confirm-cancel").addEventListener("click", () => {
    elConfirmDialog.classList.add("hidden");
    if (_confirmResolve) _confirmResolve(false);
    _confirmResolve = null;
});

$("btn-confirm-ok").addEventListener("click", () => {
    elConfirmDialog.classList.add("hidden");
    if (_confirmResolve) _confirmResolve(true);
    _confirmResolve = null;
});

// ============================================================
// Session locked screen
// ============================================================
$("token-input-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const token = elTokenInput.value.trim();
    if (!token) return;
    setStoredToken(token);
    elTokenError.textContent = "";
    showLoading(true);
    try {
        const resp = await fetch("./api/session", {
            headers: { "X-Script-Editor-Token": token },
        });
        if (resp.ok) {
            const { createAdapter: ca } = await import("./storage-adapter.js");
            const result = await ca();
            _adapter = result.adapter;
            _mode = result.mode;
            applyMode(_mode);
            showLoading(false);
            if (_mode === "termux") {
                await loadFileList();
            }
        } else {
            clearStoredToken();
            elTokenError.textContent = "Invalid token. Try again.";
            showLoading(false);
        }
    } catch (_) {
        clearStoredToken();
        elTokenError.textContent = "Could not connect to server.";
        showLoading(false);
    }
});

// ============================================================
// Server stopped -> standalone
// ============================================================
$("use-standalone-btn").addEventListener("click", async () => {
    showLoading(true);
    try {
        _adapter = new StandaloneAdapter();
        _mode = "standalone";
        applyMode(_mode);
        await loadFileList();
    } catch (e) {
        showToast("Could not enter standalone mode: " + e.message, "error");
    } finally {
        showLoading(false);
    }
});

// ============================================================
// Toast notifications
// ============================================================
function showToast(message, type) {
    const toast = document.createElement("div");
    toast.className = "toast" + (type ? " " + type : "");
    toast.textContent = message;
    elToastContainer.appendChild(toast);
    setTimeout(() => {
        if (toast.parentNode) toast.parentNode.removeChild(toast);
    }, 3000);
}

// ============================================================
// Loading overlay
// ============================================================
function showLoading(show) {
    elLoading.classList.toggle("visible", show);
}

// ============================================================
// Status exec badge
// ============================================================
function updateExecStatus() {
    // In standalone we can't know executable bit easily; skip
    elStatusExec.textContent = "-";
}

// ============================================================
// Command Palette
// ============================================================
const _palette = new CommandPalette({
    getCommands: () => [
        { id: 'save',     name: 'Save',             desc: 'Save current file',         kb: 'Ctrl+S', icon: '#ic-save' },
        { id: 'run',      name: 'Run',               desc: 'Run current script',        icon: '#ic-play' },
        { id: 'validate', name: 'Validate',          desc: 'Validate syntax',           icon: '#ic-check' },
        { id: 'new',      name: 'New Script',        desc: 'Create a new script',       icon: '#ic-plus' },
        { id: 'find',     name: 'Find / Replace',    desc: 'Open find bar',            kb: 'Ctrl+F', icon: '#ic-search' },
        { id: 'template', name: 'Insert Template',   desc: 'Pick a code template',      icon: '#ic-template' },
        { id: 'backups',  name: 'Show Backups',      desc: 'View script backups',       icon: '#ic-clock' },
        { id: 'export',   name: 'Export Script',     desc: 'Export to ~/bin or /sdcard',icon: '#ic-export' },
        { id: 'exec',     name: 'Toggle Executable', desc: 'Set/clear +x bit',          icon: '#ic-exec' },
        { id: 'delete',   name: 'Delete Script',     desc: 'Delete current script',     icon: '#ic-trash' },
        { id: 'theme',    name: 'Toggle Theme',      desc: 'Switch dark / light mode',  icon: '#ic-sun' },
        { id: 'search',   name: 'Search in Files',   desc: 'Find text across all scripts', icon: '#ic-files-search' },
    ],
    getFiles: () => _fileList || [],
    onSelect: (item) => {
        if (item._type === 'file') {
            openFile(item.name);
            return;
        }
        switch (item.id) {
            case 'save':     saveFile(); break;
            case 'run':      $("btn-run").click(); break;
            case 'validate': $("btn-validate").click(); break;
            case 'new':      $("btn-new-file").click(); break;
            case 'find':     openFindBar(); break;
            case 'template': openTemplatePicker(); break;
            case 'backups':  $("btn-backups").click(); break;
            case 'export':   $("btn-export").click(); break;
            case 'exec':     $("btn-exec-toggle").click(); break;
            case 'delete':   $("btn-delete").click(); break;
            case 'theme':    $("btn-toggle-theme").click(); break;
            case 'search':   $("btn-search-files").click(); break;
        }
    },
});

document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        _palette.open();
    }
});

// ============================================================
// Bootstrap
// ============================================================
init();
