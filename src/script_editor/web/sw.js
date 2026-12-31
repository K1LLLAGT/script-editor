// Service worker: offline-first app shell
"use strict";

const VERSION = self.__VERSION__ || "0.1.0";
const CACHE_NAME = `script-editor-v${VERSION}`;
const SHELL_FILES = [
    "./",
    "./index.html",
    "./styles.css",
    "./app.js",
    "./storage-adapter.js",
    "./validator-client.js",
    "./manifest.webmanifest",
    "./icon.svg",
    "./templates.json",
];

self.addEventListener("install", (event) => {
    event.waitUntil(
        caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_FILES))
    );
    self.skipWaiting();
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys().then((keys) =>
            Promise.all(
                keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
            )
        )
    );
    self.clients.claim();
});

self.addEventListener("fetch", (event) => {
    const url = new URL(event.request.url);
    // Determine path relative to scope
    const scope = self.registration.scope;
    const scopeUrl = new URL(scope);
    const relPath = url.pathname.slice(scopeUrl.pathname.length);
    // Never intercept /open or /api/*
    if (relPath === "open" || relPath.startsWith("api/")) {
        return;
    }
    event.respondWith(
        caches.match(event.request).then((cached) => {
            if (cached) return cached;
            return fetch(event.request).then((response) => {
                if (response.ok) {
                    const clone = response.clone();
                    caches.open(CACHE_NAME).then((c) => c.put(event.request, clone));
                }
                return response;
            });
        })
    );
});
