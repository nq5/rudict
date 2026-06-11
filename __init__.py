import importlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

from aqt import mw, gui_hooks

_DIR    = os.path.dirname(__file__)
_VENDOR = os.path.join(_DIR, 'vendor')
_MARKER = os.path.join(_VENDOR, '.installed')

with open(os.path.join(_DIR, 'reviewer.js')) as _f:
    _JS = _f.read()

# prepend vendor/ so bundled packages take priority
if _VENDOR not in sys.path:
    sys.path.insert(0, _VENDOR)

# ── pymorphy3 ──────────────────────────────────────────────────────────────────

_morph = None

def _try_load():
    global _morph
    try:
        import pymorphy3
        _morph = pymorphy3.MorphAnalyzer()
    except Exception:
        pass

_try_load()

def _setup_on_profile():
    """Install pymorphy3 into vendor/ on first run; no-op afterwards."""
    if _morph is not None:
        return
    if os.path.exists(_MARKER):
        # previously installed but load still failed - give up silently
        return

    from aqt.utils import tooltip
    tooltip("RuDict: downloading morphology data (one-time)…", period=10000)

    def install():
        os.makedirs(_VENDOR, exist_ok=True)
        subprocess.check_call([
            sys.executable, '-m', 'pip', 'install',
            '--target', _VENDOR,
            '--quiet',
            'pymorphy3',
            'pymorphy3-dicts-ru',
        ])

    def on_done(fut):
        try:
            fut.result()
        except Exception as exc:
            from aqt.utils import showWarning
            showWarning(
                "RuDict: could not install pymorphy3 into vendor/.\n\n"
                f"Error: {exc}\n\n"
                "Lookups will still work; inflection info will be absent."
            )
            return
        importlib.invalidate_caches()
        _try_load()
        if _morph is not None:
            open(_MARKER, 'w').close()
            from aqt.utils import tooltip
            tooltip("RuDict: morphology ready", period=3000)

    mw.taskman.run_in_background(install, on_done)


gui_hooks.profile_did_open.append(_setup_on_profile)

# ── morphological analysis ─────────────────────────────────────────────────────

_POS = {
    'NOUN': 'noun',   'VERB': 'verb',       'INFN': 'verb (inf.)',
    'ADJF': 'adj.',   'ADJS': 'adj. (sh.)', 'ADVB': 'adverb',
    'NPRO': 'pron.',  'PRED': 'pred.',       'PREP': 'prep.',
    'CONJ': 'conj.',  'PRCL': 'particle',   'INTJ': 'interjection',
    'NUMR': 'num.',   'PRTF': 'participle',  'PRTS': 'part. (sh.)',
    'GRND': 'gerund',
}
_CASE    = {'nomn': 'nom.', 'gent': 'gen.', 'datv': 'dat.',
            'accs': 'acc.', 'ablt': 'instr.', 'loct': 'prep.', 'voct': 'voc.'}
_GENDER  = {'masc': 'masc.', 'femn': 'fem.', 'neut': 'neut.'}
_NUMBER  = {'sing': 'sg.', 'plur': 'pl.'}
_TENSE   = {'past': 'past', 'pres': 'pres.', 'futr': 'fut.'}
_PERSON  = {'1per': '1st', '2per': '2nd', '3per': '3rd'}
_ASPECT  = {'perf': 'pf.', 'impf': 'impf.'}
_ANIMACY = {'anim': 'anim.', 'inan': 'inan.'}
_MOOD    = {'impr': 'imperative'}
_VERB_POS = {'VERB', 'INFN', 'GRND', 'PRTF', 'PRTS'}


def _morph_summary(word):
    """Return (lemma, morph_line). Falls back to (word, '') if unavailable."""
    if _morph is None:
        return word, ''
    parses = _morph.parse(word)
    if not parses:
        return word, ''
    p   = parses[0]
    tag = p.tag

    pos_key   = tag.POS or ''
    pos_label = _POS.get(pos_key, pos_key.lower())
    bits = []

    if pos_key in _VERB_POS and tag.aspect:
        bits.append(_ASPECT.get(tag.aspect, tag.aspect))
    if tag.gender:
        bits.append(_GENDER.get(tag.gender, tag.gender))
    if pos_key == 'NOUN' and tag.animacy:
        bits.append(_ANIMACY.get(tag.animacy, tag.animacy))
    if tag.case:
        bits.append(_CASE.get(tag.case, tag.case))
    if tag.number:
        bits.append(_NUMBER.get(tag.number, tag.number))
    if tag.tense:
        bits.append(_TENSE.get(tag.tense, tag.tense))
    if tag.person:
        bits.append(f"{_PERSON.get(tag.person, tag.person)} p.")
    if tag.mood and tag.mood in _MOOD:
        bits.append(_MOOD[tag.mood])

    morph_str = pos_label + (' · ' + ' · '.join(bits) if bits else '')
    return p.normal_form, morph_str


# ── Anki hooks ─────────────────────────────────────────────────────────────────

# card_will_show: recommended by Anki docs for reviewer JS injection
# Runs on every card render; the _rudictLoaded guard in JS makes it idempotent
# 'Answer' in kind -> activate lookups; otherwise deactivate (front side only)
def _card_will_show(text: str, card, kind: str) -> str:
    if not any(kind.startswith(p) for p in ('review', 'preview', 'clayout')):
        return text
    fn = 'rudictActivate' if 'Answer' in kind else 'rudictDeactivate'
    return (
        text
        + f'<script>{_JS}</script>'
        + f'<script>window.{fn} && window.{fn}();</script>'
    )


def _on_msg(handled, message, context):
    if not message.startswith('rudict:'):
        return handled
    word = message[7:].strip()
    if not word:
        return (True, None)

    lemma, morph = _morph_summary(word)

    def fetch():
        return _wiktionary(lemma)

    def done(fut):
        try:
            html = _build_html(word, lemma, morph, fut.result())
        except Exception as exc:
            html = (
                f'<span class="rd-word">{word}</span><br>'
                f'<span class="rd-err">{exc}</span>'
            )
        if mw.reviewer and mw.reviewer.web:
            mw.reviewer.web.eval(
                f'window.rudictShow && window.rudictShow({json.dumps(html)});'
            )

    mw.taskman.run_in_background(fetch, done)
    return (True, None)


gui_hooks.card_will_show.append(_card_will_show)
gui_hooks.webview_did_receive_js_message.append(_on_msg)


# ── dictionary ─────────────────────────────────────────────────────────────────

def _wiktionary(word):
    url = (
        'https://en.wiktionary.org/api/rest_v1/page/definition/'
        + urllib.parse.quote(word)
    )
    req = urllib.request.Request(url, headers={'User-Agent': 'AnkiRuDict/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=7) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {}
        raise


def _strip(s):
    return re.sub(r'<[^>]+>', '', s)


def _build_html(word, lemma, morph, data):
    close = (
        '<span class="rd-close" '
        'onclick="document.getElementById(\'rudict-overlay\').style.display=\'none\'">'
        '&#x2715;</span>'
    )

    if word.lower() != lemma.lower():
        word_html = (
            f'<span class="rd-word">{word}</span>'
            f'<span class="rd-arrow"> → </span>'
            f'<span class="rd-lemma">{lemma}</span>'
        )
    else:
        word_html = f'<span class="rd-word">{word}</span>'

    morph_html = f'<div class="rd-morph">{morph}</div>' if morph else ''
    parts = [f'<div class="rd-header">{close}{word_html}</div>{morph_html}']

    parts.append('<hr class="rd-hr">')

    found = False
    for lang in ('ru', 'en'):
        for entry in data.get(lang, []):
            defs = entry.get('definitions', [])
            if not defs:
                continue
            found = True
            pos = entry.get('partOfSpeech', '')
            if pos:
                parts.append(f'<div class="rd-pos">{pos}</div>')
            for idx, d in enumerate(defs[:5], 1):
                defn = _strip(d.get('definition', ''))
                parts.append(f'<div class="rd-def">{idx}. {defn}</div>')
                parsed = d.get('parsedExamples') or []
                raw    = d.get('examples') or []
                if parsed:
                    ex = parsed[0]
                    ru = _strip(ex.get('example', ''))
                    en = _strip(ex.get('translation', ''))
                    if ru:
                        parts.append(f'<div class="rd-ex">» {ru}</div>')
                    if en:
                        parts.append(f'<div class="rd-ex-tr">{en}</div>')
                elif raw:
                    parts.append(f'<div class="rd-ex">» {_strip(raw[0])}</div>')

    if not found:
        parts.append(
            f'<span class="rd-err">No Wiktionary entry for "{lemma}"</span>'
        )

    return ''.join(parts)
