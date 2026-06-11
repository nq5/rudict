(function () {
    if (window._rudictLoaded) return;
    window._rudictLoaded = true;
    window._rudictActive = false;

    const style = document.createElement('style');
    style.textContent = `
        /* Light theme variables (default) */
        :root {
            --rd-bg:           #ffffff;
            --rd-fg:           #1a1a1a;
            --rd-border:       #d4d4d4;
            --rd-shadow:       rgba(0,0,0,0.15);
            --rd-scrollbar:    #c0c0c0;
            --rd-word:         #1755c2;
            --rd-arrow:        #888888;
            --rd-lemma:        #047481;
            --rd-morph:        #5f8a8a;
            --rd-hr:           #e4e4e4;
            --rd-pos:          #2d6a2d;
            --rd-ex:           #444444;
            --rd-ex-tr:        #777777;
            --rd-err:          #c0392b;
            --rd-close:        #999999;
            --rd-close-hover:  #1a1a1a;
        }

        /* Dark theme variables — Anki night mode class */
        body.night_mode, body.nightMode {
            --rd-bg:           #2b2b2b;
            --rd-fg:           #e0e0e0;
            --rd-border:       #454545;
            --rd-shadow:       rgba(0,0,0,0.5);
            --rd-scrollbar:    #505050;
            --rd-word:         #82aaff;
            --rd-arrow:        #666666;
            --rd-lemma:        #7dd3fc;
            --rd-morph:        #5ab0b0;
            --rd-hr:           #3c3c3c;
            --rd-pos:          #7ec47e;
            --rd-ex:           #cccccc;
            --rd-ex-tr:        #999999;
            --rd-err:          #ff7070;
            --rd-close:        #666666;
            --rd-close-hover:  #e0e0e0;
        }

        @media (prefers-color-scheme: dark) {
            :root {
                --rd-bg:           #2b2b2b;
                --rd-fg:           #e0e0e0;
                --rd-border:       #454545;
                --rd-shadow:       rgba(0,0,0,0.5);
                --rd-scrollbar:    #505050;
                --rd-word:         #82aaff;
                --rd-arrow:        #666666;
                --rd-lemma:        #7dd3fc;
                --rd-morph:        #5ab0b0;
                --rd-hr:           #3c3c3c;
                --rd-pos:          #7ec47e;
                --rd-ex:           #cccccc;
                --rd-ex-tr:        #999999;
                --rd-err:          #ff7070;
                --rd-close:        #666666;
                --rd-close-hover:  #e0e0e0;
            }
        }

        #rudict-overlay {
            display: none;
            position: fixed;
            background: var(--rd-bg);
            color: var(--rd-fg);
            border: 1px solid var(--rd-border);
            border-radius: 10px;
            padding: 14px 16px;
            max-width: 440px;
            min-width: 180px;
            max-height: 55vh;
            overflow-y: auto;
            z-index: 99999;
            font-family: 'Segoe UI', system-ui, sans-serif;
            font-size: 14px;
            box-shadow: 0 8px 32px var(--rd-shadow);
            line-height: 1.6;
            cursor: default;
        }
        #rudict-overlay::-webkit-scrollbar { width: 6px; }
        #rudict-overlay::-webkit-scrollbar-thumb { background: var(--rd-scrollbar); border-radius: 3px; }

        .rd-header { position: relative; text-align: center; padding: 0 24px; }
        .rd-close  { position: absolute; right: 0; top: 0; cursor: pointer;
                     color: var(--rd-close); font-size: 18px; line-height: 1; }
        .rd-close:hover { color: var(--rd-close-hover); }

        .rd-word   { font-size: 18px; font-weight: bold; color: var(--rd-word); }
        .rd-arrow  { color: var(--rd-arrow); font-size: 15px; }
        .rd-lemma  { font-size: 16px; font-weight: bold; color: var(--rd-lemma); }

        .rd-morph  { font-size: 12px; color: var(--rd-morph); margin-top: 3px;
                     letter-spacing: 0.3px; }

        .rd-hr     { border: none; border-top: 1px solid var(--rd-hr);
                     margin: 8px 0; }

        .rd-pos    { font-size: 11px; color: var(--rd-pos); text-transform: uppercase;
                     letter-spacing: 1px; margin-top: 6px; margin-bottom: 2px; }
        .rd-def    { margin: 2px 0; font-weight: bold; }
        .rd-ex     { font-size: 14px; color: var(--rd-ex); margin-left: 12px; }
        .rd-ex-tr  { font-size: 14px; color: var(--rd-ex-tr); margin-left: 12px; }
        .rd-err    { color: var(--rd-err); font-style: italic; }
    `;
    document.head.appendChild(style);

    const overlay = document.createElement('div');
    overlay.id = 'rudict-overlay';
    document.body.appendChild(overlay);

    document.addEventListener('click', e => {
        if (!overlay.contains(e.target)) overlay.style.display = 'none';
    });
    document.addEventListener('keydown', e => {
        if (e.key === 'Escape') overlay.style.display = 'none';
    });

    function wordAt(x, y) {
        const range = document.caretRangeFromPoint(x, y);
        if (!range || range.startContainer.nodeType !== Node.TEXT_NODE) return '';
        const text = range.startContainer.textContent;
        const i    = range.startOffset;
        // Unicode block Ѐ–ӿ covers all cyrillic
        const isCyr = c => /[Ѐ-ӿ]/.test(c);
        const isLat = c => /[a-zA-Z]/.test(c);
        const test  = isCyr(text[i]) ? isCyr : (isLat(text[i]) ? isLat : null);
        if (!test) return '';
        let s = i, e = i;
        while (s > 0 && test(text[s - 1])) s--;
        while (e < text.length && test(text[e])) e++;
        return text.slice(s, e);
    }

    document.addEventListener('dblclick', e => {
        if (!window._rudictActive) return;

        // prefer manual text selection, fallback to word under cursor
        let word = '';
        const sel = window.getSelection();
        if (sel && sel.toString().trim()) {
            word = sel.toString().trim().replace(/[^Ѐ-ӿa-zA-Z]/g, '');
        }
        if (!word) word = wordAt(e.clientX, e.clientY);
        if (word.length < 2) return;

        e.preventDefault();

        const ox = Math.min(e.clientX, window.innerWidth  - 460);
        const oy = Math.min(e.clientY + 20, window.innerHeight - 180);
        overlay.style.left = ox + 'px';
        overlay.style.top  = oy + 'px';
        overlay.innerHTML  =
            `<span class="rd-word">${word}</span><br>` +
            `<em style="color:var(--rd-arrow)">looking up…</em>`;
        overlay.style.display = 'block';

        pycmd('rudict:' + word);
    });

    window.rudictShow       = html => { overlay.innerHTML = html; overlay.style.display = 'block'; };
    window.rudictActivate   = ()   => { window._rudictActive = true; };
    window.rudictDeactivate = ()   => { window._rudictActive = false; overlay.style.display = 'none'; };
})();
