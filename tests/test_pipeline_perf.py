"""Parity and golden tests for Bolt #9 fast-path sentence tokenizer."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import re
import sys
import tempfile

import pytest

from punakyna import backend_voikko, pipeline
from scripts.bench import make_dirty_finnish_doc

ROOT = Path(__file__).resolve().parent.parent
BASELINE_COMMIT = '3ca0443'

# Frozen golden cases covering Unicode/emoji/CRLF/spelling/grammar/hyphen/decimal offsets.
GOLDEN_CASES = [
    (
        'Tämä on hyvä  esimerkki.\r\nJa tässä virheellinen kirjoitusasuu 🎉 öljy.',
        [
            ('VOIKKO_GC', 'style', 'style', 12, 14, 'Poista ylimääräinen väli.'),
            ('SPELL', 'spelling', 'error', 48, 61,
             'Tuntematon tai virheellinen sana "kirjoitusasuu".'),
        ],
    ),
    (
        'Hinta on 0,21 % (libvoikko:n 1990-luvulla, 2026-12-30).',
        [
            ('SPELL', 'spelling', 'error', 17, 28,
             'Tuntematon tai virheellinen sana "libvoikko:n".'),
            ('TYPO_DATE_FORMAT', 'style', 'warning', 43, 53,
             'Suomenkielisessä tekstissä päiväys merkitään nousevasti pistein ("30.12.2026"). Laskeva ISO-muoto on standardinmukainen mutta ei suositeltu.'),
        ],
    ),
    (
        'Minä ovat kotona ja ja syön öljyä.',
        [
            ('PRON_VERB_AGREEMENT', 'grammar', 'error', 5, 9,
             'Persoonakongruenssi: pronominin "Minä" kanssa verbin tulee olla yksikön 1. persoonassa, mutta "ovat" on monikon 3. persoonaa.'),
            ('DOUBLE_WORD', 'grammar', 'error', 20, 22,
             'Sana "ja" toistuu peräkkäin.'),
        ],
    ),
]


def _tuple_key(s):
    return (s.rule, s.category, s.severity, s.start, s.end, s.message, tuple(s.replacements))


def _load_baseline_pipeline():
    """Load punakyna/pipeline.py from BASELINE_COMMIT, or return None if unavailable."""
    proc = subprocess.run(
        ['git', 'cat-file', '-e', f'{BASELINE_COMMIT}:punakyna/pipeline.py'],
        cwd=str(ROOT),
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    src = subprocess.run(
        ['git', 'show', f'{BASELINE_COMMIT}:punakyna/pipeline.py'],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8',
        check=True,
    ).stdout
    with tempfile.NamedTemporaryFile(
        mode='w',
        suffix='.py',
        dir=str(ROOT / 'punakyna'),
        prefix='_baseline_pipeline_',
        encoding='utf-8',
        delete=False,
    ) as tf:
        tf.write(src)
        tmp_path = Path(tf.name)
    try:
        import importlib.util

        mod_name = f'punakyna.{tmp_path.stem}'
        spec = importlib.util.spec_from_file_location(mod_name, tmp_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
        return mod, mod_name
    finally:
        tmp_path.unlink(missing_ok=True)


def _parity_corpus():
    cases = [
        ('README.md', (ROOT / 'README.md').read_text(encoding='utf-8')),
        ('TODO.md', (ROOT / 'TODO.md').read_text(encoding='utf-8')),
        ('dirty_20p', make_dirty_finnish_doc(20, 0)),
        ('unicode_emoji_crlf', 'Hei 🎉 äiti ja öljy.\r\nTämä on  testi.\r\nVirheellinen kirjoitusasuu!'),
        ('tricky_punct', '0,21 % 10:30 a.1 1.a a’b a-b a- -b ab-/cd a...b a--b http://x.fi a@b.fi'),
        ('edges_trailing_hyphen', 'merkki- ja muoto-opillinen "a-" `b-` *c-* (d-) [e-] a-, b'),
        ('empty', ''),
        ('whitespace_only', '   \r\n\t  '),
    ]
    for jf in ('eval/smoke_clean.jsonl', 'eval/smoke_errors.jsonl'):
        p = ROOT / jf
        if p.is_file():
            for idx, line in enumerate(p.read_text(encoding='utf-8').splitlines()):
                if line.strip():
                    obj = json.loads(line)
                    if 'text' in obj:
                        cases.append((f'{jf}:{idx}', obj['text']))
    return cases


def test_fast_tokenize_matches_libvoikko_on_corpus_and_pairs():
    voikko = backend_voikko.get_voikko()
    # Exhaustive 2-char separator combinations covering libvoikko quirks.
    neighbors = list('a1äé -.:,/()"*`–”—;!?[]{}%€#')
    for core in ('a', '1', 'ä', 'é'):
        for sep in ('-', '.', ':', ','):
            for ch in neighbors:
                for txt in (core + sep + ch, ch + sep + core):
                    fast = pipeline._fast_tokenize_sentence(txt)
                    if fast is None:
                        continue
                    expected = [(t.tokenText, t.tokenType) for t in voikko.tokens(txt)]
                    got = [(t.text, t.ttype) for t in fast]
                    assert got == expected, f'Mismatch on {txt!r}: {got!r} != {expected!r}'

    # Real corpus sentences (README.md, TODO.md, dirty_20p, tricky strings).
    for name, text in _parity_corpus():
        for sent in voikko.sentences(text):
            st = sent.sentenceText
            fast = pipeline._fast_tokenize_sentence(st)
            if fast is None:
                continue
            expected = [(t.tokenText, t.tokenType) for t in voikko.tokens(st)]
            got = [(t.text, t.ttype) for t in fast]
            assert got == expected, f'Mismatch in {name}: {st[:80]!r}'
            assert all(
                st[t.start:t.end] == t.text and t.is_word == (t.ttype == 1)
                for t in fast
            )


def test_fast_tokenize_covers_dirty_doc_and_readme_majority():
    voikko = backend_voikko.get_voikko()
    dirty_sents = [s.sentenceText for s in voikko.sentences(make_dirty_finnish_doc(20, 0))]
    assert all(pipeline._fast_tokenize_sentence(s) is not None for s in dirty_sents)

    readme_sents = [s.sentenceText for s in voikko.sentences((ROOT / 'README.md').read_text(encoding='utf-8'))]
    hits = sum(1 for s in readme_sents if pipeline._fast_tokenize_sentence(s) is not None)
    assert hits / len(readme_sents) >= 0.85


def test_check_text_parity_vs_baseline_commit():
    loaded = _load_baseline_pipeline()
    if loaded is None:
        pytest.skip(f'baseline commit {BASELINE_COMMIT} not available (shallow clone)')
    baseline, mod_name = loaded
    try:
        for name, text in _parity_corpus():
            got_raw = pipeline.check_text(text)
            exp_raw = baseline.check_text(text)
            assert len(got_raw) == len(exp_raw), f'Count mismatch vs {BASELINE_COMMIT} on {name}'
            for g, e in zip(got_raw, exp_raw):
                if e.rule == 'SPELL_UNKNOWN' and g.rule == 'SPELL':
                    # Intentional since 0.1.33: capitalised words with a tripled letter are typos.
                    assert re.search(r'(.)\1\1', text[g.start:g.end].lower()), (name, g, e)
                    assert (g.severity, g.start, g.end) == ('error', e.start, e.end), (name, g, e)
                    assert tuple(g.replacements) == tuple(e.replacements), (name, g, e)
                    continue
                if (g.rule == e.rule == 'VOIKKO_GC' and e.replacements == []
                        and g.replacements == ['']):
                    # Intentional (punakyna/autofix.py): a grammar finding whose
                    # only correction is mechanical now carries it, and the span
                    # may cover the comma in front of a trailing conjunction
                    # ("maitoa, ja." -> "maitoa.").
                    assert g.message == e.message, (name, g, e)
                    assert g.start <= e.start and g.end == e.end, (name, g, e)
                    assert text[g.start:e.start].strip(' ,\t') == '', (name, g, e)
                    continue
                # Core diagnostic fields must always match 100%.
                assert _tuple_key(g)[:6] == _tuple_key(e)[:6], f'Parity mismatch vs {BASELINE_COMMIT} on {name}: {g!r} vs {e!r}'
                if g.rule in ('SPELL', 'SPELL_UNKNOWN') and pipeline._skip_suggest(text[g.start:g.end]):
                    # Intentional Roadmap #7 skip: no suggestions on code-like / dotted / edge-hyphen tokens.
                    assert g.replacements == [], (name, text[g.start:g.end], g.replacements)
                else:
                    assert tuple(g.replacements) == tuple(e.replacements), (name, text[g.start:g.end], g, e)
    finally:
        sys.modules.pop(mod_name, None)


def test_check_text_frozen_golden_sanity():
    for text, expected in GOLDEN_CASES:
        got = pipeline.check_text(text)
        got_core = [(s.rule, s.category, s.severity, s.start, s.end, s.message) for s in got]
        if not expected:
            assert got_core == [], f'Unexpected findings on {text!r}: {got_core}'
        else:
            for exp in expected:
                assert exp in got_core, f'Missing {exp!r} in {got_core!r} for {text!r}'
        for s in got:
            assert 0 <= s.start <= s.end <= len(text)
