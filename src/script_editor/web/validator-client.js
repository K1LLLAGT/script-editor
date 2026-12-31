// Advisory client-side syntax hints (no server required)
"use strict";

export function validateClient(content, filename) {
    const issues = [];
    if (!content) return issues;

    // CRLF check
    if (content.includes("\r\n")) {
        issues.push({ severity: "warning", message: "CRLF line endings detected" });
    }

    // Shebang check
    const lines = content.split("\n");
    const firstLine = lines[0] || "";
    if (!firstLine.startsWith("#!")) {
        issues.push({ severity: "info", message: "No shebang line found" });
    }

    const ext = (filename || "").split(".").pop().toLowerCase();

    if (ext === "sh" || ext === "bash") {
        _checkBash(content, issues);
    } else if (ext === "py") {
        _checkPython(content, issues);
    } else if (ext === "js" || ext === "mjs") {
        _checkJS(content, issues);
    }

    return issues;
}

function _checkBash(content, issues) {
    const lines = content.split("\n");
    // Trailing spaces
    lines.forEach((line, i) => {
        if (line.endsWith(" ") || line.endsWith("\t")) {
            issues.push({ severity: "info", message: `Line ${i + 1}: trailing whitespace` });
        }
    });
    // Unclosed quotes (simple heuristic)
    const singleCount = (content.match(/'/g) || []).length;
    const doubleCount = (content.match(/(?<!\\)"/g) || []).length;
    if (singleCount % 2 !== 0) {
        issues.push({ severity: "warning", message: "Possibly unclosed single quote" });
    }
    if (doubleCount % 2 !== 0) {
        issues.push({ severity: "warning", message: "Possibly unclosed double quote" });
    }
}

function _checkPython(content, issues) {
    // Check indentation inconsistency (tabs vs spaces)
    const hasTabs = /^\t/m.test(content);
    const hasSpaces = /^ /m.test(content);
    if (hasTabs && hasSpaces) {
        issues.push({ severity: "warning", message: "Mixed tabs and spaces for indentation" });
    }
}

function _checkJS(content, issues) {
    // Unclosed braces
    const opens = (content.match(/\{/g) || []).length;
    const closes = (content.match(/\}/g) || []).length;
    if (opens !== closes) {
        issues.push({ severity: "warning", message: `Unbalanced braces: ${opens} open, ${closes} close` });
    }
}
