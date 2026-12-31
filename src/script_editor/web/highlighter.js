// Syntax Highlighter — tokenizer-based, no dependencies
"use strict";

export function detectLang(filename) {
    if (!filename) return null;
    const ext = filename.split('.').pop().toLowerCase();
    if (ext === 'sh' || ext === 'bash') return 'bash';
    if (ext === 'py') return 'python';
    if (ext === 'js' || ext === 'mjs') return 'javascript';
    return null;
}

function escapeHtml(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function tokenize(text, rules) {
    const parts = [];
    let pos = 0;
    while (pos < text.length) {
        let matched = false;
        for (const { type, re } of rules) {
            re.lastIndex = pos;
            const m = re.exec(text);
            if (m) {
                parts.push(`<span class="hl-${type}">${escapeHtml(m[0])}</span>`);
                pos += m[0].length;
                matched = true;
                break;
            }
        }
        if (!matched) {
            parts.push(escapeHtml(text[pos]));
            pos++;
        }
    }
    return parts.join('');
}

const BASH_RULES = [
    { type: 'comment', re: /^#!.+/y },
    { type: 'comment', re: /#[^\n]*/y },
    { type: 'string',  re: /\$'(?:[^'\\]|\\.)*'/y },
    { type: 'string',  re: /"(?:[^"\\`$]|\\.|\$[^{(]|\${[^}]*})*"/y },
    { type: 'string',  re: /'[^']*'/y },
    { type: 'variable',re: /\$\{[^}]*\}/y },
    { type: 'variable',re: /\$[a-zA-Z_][a-zA-Z0-9_]*/y },
    { type: 'variable',re: /\$[0-9#@*?!$-]/y },
    { type: 'keyword', re: /\b(?:if|then|else|elif|fi|for|in|do|done|while|until|case|esac|function|return|local|export|readonly|source|break|continue|shift|unset|declare|typeset|trap|exit)\b/y },
    { type: 'builtin', re: /\b(?:echo|printf|read|cd|ls|mkdir|rm|mv|cp|cat|grep|sed|awk|find|test|true|false|set|eval|exec|type|which|command|alias|pwd|sleep|date|basename|dirname|wc|sort|cut|tr|head|tail|xargs)\b/y },
    { type: 'number',  re: /\b[0-9]+\b/y },
];

const PYTHON_RULES = [
    { type: 'string',    re: /"""[\s\S]*?"""/y },
    { type: 'string',    re: /'''[\s\S]*?'''/y },
    { type: 'comment',   re: /#[^\n]*/y },
    { type: 'decorator', re: /@[a-zA-Z_][a-zA-Z0-9_.]*\b/y },
    { type: 'string',    re: /f"(?:[^"\\]|\\.)*"/y },
    { type: 'string',    re: /f'(?:[^'\\]|\\.)*'/y },
    { type: 'string',    re: /"(?:[^"\\]|\\.)*"/y },
    { type: 'string',    re: /'(?:[^'\\]|\\.)*'/y },
    { type: 'keyword',   re: /\b(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield)\b/y },
    { type: 'number',    re: /\b(?:0x[0-9a-fA-F]+|0b[01]+|[0-9]+(?:\.[0-9]*)?(?:[eE][+-]?[0-9]+)?)\b/y },
];

const JS_RULES = [
    { type: 'comment', re: /\/\*[\s\S]*?\*\//y },
    { type: 'comment', re: /\/\/[^\n]*/y },
    { type: 'string',  re: /`(?:[^`\\]|\\.)*`/y },
    { type: 'string',  re: /"(?:[^"\\]|\\.)*"/y },
    { type: 'string',  re: /'(?:[^'\\]|\\.)*'/y },
    { type: 'keyword', re: /\b(?:break|case|catch|class|const|continue|debugger|default|delete|do|else|export|extends|finally|for|function|if|import|in|instanceof|let|new|return|static|super|switch|this|throw|try|typeof|var|void|while|with|yield|async|await|of|from)\b/y },
    { type: 'builtin', re: /\b(?:true|false|null|undefined|NaN|Infinity|console|Math|Object|Array|String|Number|Boolean|Promise|Set|Map|Error|JSON|window|document)\b/y },
    { type: 'number',  re: /\b(?:0x[0-9a-fA-F]+|0b[01]+|[0-9]+(?:\.[0-9]*)?(?:[eE][+-]?[0-9]+)?n?)\b/y },
];

const LANG_RULES = { bash: BASH_RULES, python: PYTHON_RULES, javascript: JS_RULES };

export function highlight(text, lang) {
    const rules = LANG_RULES[lang];
    if (!rules) return escapeHtml(text);
    // Skip highlighting for very large files (performance)
    if (text.length > 150000) return escapeHtml(text);
    return tokenize(text, rules);
}
