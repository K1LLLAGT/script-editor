// Command Palette — opens with Ctrl+K, searches commands and files.
"use strict";

export class CommandPalette {
    constructor({ getCommands, getFiles, onSelect }) {
        this._getCommands = getCommands;
        this._getFiles = getFiles;
        this._onSelect = onSelect;
        this._activeIdx = 0;
        this._items = [];
        this._overlay = document.getElementById('cmd-palette');
        this._input = document.getElementById('cmd-input');
        this._results = document.getElementById('cmd-results');
        this._bindEvents();
    }

    open() {
        this._overlay.classList.remove('hidden');
        this._input.value = '';
        this._render('');
        this._input.focus();
    }

    close() {
        this._overlay.classList.add('hidden');
        this._items = [];
        this._activeIdx = 0;
    }

    _render(query) {
        const q = query.trim().toLowerCase();
        const commands = this._getCommands().filter(c =>
            !q || c.name.toLowerCase().includes(q) || (c.desc || '').toLowerCase().includes(q)
        );
        const files = this._getFiles().filter(f =>
            !q || f.name.toLowerCase().includes(q)
        );

        this._items = [
            ...commands.map(c => ({ ...c, _type: 'command' })),
            ...files.map(f => ({ ...f, _type: 'file' })),
        ];
        this._activeIdx = 0;
        this._results.innerHTML = '';

        if (!this._items.length) {
            const empty = document.createElement('div');
            empty.className = 'cmd-empty';
            empty.textContent = 'No results';
            this._results.appendChild(empty);
            return;
        }

        // Commands group
        if (commands.length) {
            const lbl = document.createElement('div');
            lbl.className = 'cmd-group-label';
            lbl.textContent = 'Commands';
            this._results.appendChild(lbl);
            commands.forEach((c, i) => this._renderItem(c, i, 'command'));
        }

        // Files group
        if (files.length) {
            const lbl = document.createElement('div');
            lbl.className = 'cmd-group-label';
            lbl.textContent = 'Files';
            this._results.appendChild(lbl);
            files.forEach((f, i) => this._renderItem(f, commands.length + i, 'file'));
        }

        this._setActive(0);
    }

    _renderItem(item, idx, type) {
        const el = document.createElement('div');
        el.className = 'cmd-item';
        el.dataset.idx = idx;
        el.setAttribute('role', 'option');

        const iconBox = document.createElement('div');
        iconBox.className = 'cmd-item-icon';
        const svgNS = 'http://www.w3.org/2000/svg';
        const svg = document.createElementNS(svgNS, 'svg');
        svg.setAttribute('class', 'icon');
        svg.setAttribute('aria-hidden', 'true');
        const use = document.createElementNS(svgNS, 'use');
        use.setAttribute('href', type === 'file' ? '#ic-template' : (item.icon || '#ic-exec'));
        svg.appendChild(use);
        iconBox.appendChild(svg);

        const textBox = document.createElement('div');
        textBox.className = 'cmd-item-text';

        const name = document.createElement('div');
        name.className = 'cmd-item-name';
        name.textContent = item.name;

        textBox.appendChild(name);

        if (item.desc) {
            const desc = document.createElement('div');
            desc.className = 'cmd-item-desc';
            desc.textContent = item.desc;
            textBox.appendChild(desc);
        }

        el.appendChild(iconBox);
        el.appendChild(textBox);

        if (item.kb) {
            const kb = document.createElement('span');
            kb.className = 'cmd-item-kb';
            kb.textContent = item.kb;
            el.appendChild(kb);
        }

        el.addEventListener('mousedown', (e) => {
            e.preventDefault();
            this._execute(idx);
        });

        this._results.appendChild(el);
    }

    _setActive(idx) {
        this._activeIdx = Math.max(0, Math.min(idx, this._items.length - 1));
        for (const el of this._results.querySelectorAll('.cmd-item')) {
            const i = parseInt(el.dataset.idx, 10);
            el.classList.toggle('active', i === this._activeIdx);
        }
        // Scroll active item into view
        const active = this._results.querySelector('.cmd-item.active');
        if (active) active.scrollIntoView({ block: 'nearest' });
    }

    _execute(idx) {
        const item = this._items[idx];
        if (!item) return;
        this.close();
        this._onSelect(item);
    }

    _bindEvents() {
        this._input.addEventListener('input', () => this._render(this._input.value));

        this._input.addEventListener('keydown', (e) => {
            if (e.key === 'ArrowDown') {
                e.preventDefault();
                this._setActive(this._activeIdx + 1);
            } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                this._setActive(this._activeIdx - 1);
            } else if (e.key === 'Enter') {
                e.preventDefault();
                this._execute(this._activeIdx);
            } else if (e.key === 'Escape') {
                this.close();
            }
        });

        // Click outside the box closes it
        this._overlay.addEventListener('mousedown', (e) => {
            if (e.target === this._overlay) this.close();
        });
    }
}
