#!/usr/bin/env node
"use strict";

const args = process.argv.slice(2);

function usage() {
    console.error("Usage: node_cli.js [--help] [args...]");
}

if (args.includes("--help") || args.includes("-h")) {
    usage();
    process.exit(0);
}

function main() {
    console.log("Hello from Node CLI");
    console.log("Arguments:", args);
}

main();
