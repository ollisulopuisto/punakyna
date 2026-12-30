"""Regression tests for libvoikko 4.3.3 silent GC cliffs in long documents."""
from pathlib import Path

import pytest

from punakyna import pipeline
from punakyna.pipeline import (
    _GC_CHUNK_THRESHOLD,
    _iter_gc_chunks,
    _voikko_gc_suggestions,
    check_text,
)
from punakyna.voikko_gc import VoikkoGC

ROOT = Path(__file__).resolve().parent.parent


def _gc_or_skip():
    try:
        return VoikkoGC()
    except Exception as e:
        pytest.skip('libvoikko ei ladattavissa: %s' % e)


def test_long_multi_paragraph_catches_error_past_cliff():
    _gc_or_skip()
    clean_para = (
        'Suomen kieli on uralilainen kieli, jota puhutaan Suomessa. '
        'Tässä kappaleessa ei ole kielioppivirheitä.'
    )
    tail = 'Lopussa on  kaksoisväli ja ja toisto.'
    # >15 KB and >200 sentences (libvoikko stops after 200 sentences unsplit).
    doc = '\n\n'.join([clean_para] * 190 + [tail])
    assert len(doc) > 15_000

    # Baseline proof: raw unsplit VoikkoGC silently drops the tail error.
    raw = pipeline._get_gc().check(doc)
    assert not any(e.start >= len(doc) - len(tail) for e in raw)

    suggs = _voikko_gc_suggestions(doc)
    ds_pos = doc.index('  ', len(doc) - len(tail))
    dup_pos = doc.index('ja ja', len(doc) - len(tail))
    assert any(s.start == ds_pos and doc[s.start:s.end] == '  ' for s in suggs)
    assert any(s.start == dup_pos and doc[s.start:s.end] == 'ja ja' for s in suggs)


def test_long_single_paragraph_splits_at_sentence_boundaries():
    _gc_or_skip()
    sent = 'Suomen kieli on kaunis ja monipuolinen kieli, jota puhutaan laajasti. '
    tail = 'Lopussa on  kaksoisväli.'
    doc = sent * 220 + tail
    assert len(doc) > 15_000

    suggs = _voikko_gc_suggestions(doc)
    ds_pos = doc.index('  ')
    assert [(s.start, s.end, doc[s.start:s.end]) for s in suggs] == [
        (ds_pos, ds_pos + 2, '  ')
    ]


def test_readme_and_style_advice_do_not_bail_out():
    _gc_or_skip()
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    style_doc = (ROOT / 'docs' / 'style-advice.md').read_text(encoding='utf-8')

    # Unsplit README.md silently returns 0 errors because of the 500-token GC cliff.
    assert pipeline._get_gc().check(readme) == []

    readme_suggs = _voikko_gc_suggestions(readme)
    assert len(readme_suggs) >= 20
    assert any(s.start > 5396 for s in readme_suggs)
    for s in readme_suggs:
        assert 0 <= s.start <= s.end <= len(readme)

    style_suggs = _voikko_gc_suggestions(style_doc)
    assert len(style_suggs) >= 5
    for s in style_suggs:
        assert 0 <= s.start <= s.end <= len(style_doc)


def test_emoji_crlf_finnish_offsets_across_chunk_boundaries():
    _gc_or_skip()
    p_clean = (
        'Tässä kappaleessa on ääkkösiä äöå ÄÖÅ sekä emojeja 😀🎉🚀🇫🇮 '
        'ja rivinvaihto.\r\nToinen rivi pysyy puhtaana.'
    )
    p_before = 'Alussa 😀🇫🇮 ääkköset ja  kaksoisväli ennen rajaa.'
    p_after = 'Lopussa 🎉  toinen kaksoisväli sekä ja ja toisto.'
    p_name = 'Díaz Díaz kirjoitti hyvän tekstin.'
    doc = '\r\n\r\n'.join(
        [p_before] + [p_clean] * 60 + [p_name, p_after]
    )
    assert len(doc) > _GC_CHUNK_THRESHOLD + 2000

    suggs = _voikko_gc_suggestions(doc)
    # Exact spans match the original text everywhere; no duplicates.
    spans = [(s.start, s.end, s.severity) for s in suggs]
    assert len(spans) == len(set(spans))

    ds_before = doc.index('ja  kaksoisväli') + 2
    ds_after = doc.index('🎉  toinen') + 1
    dup_after = doc.index('ja ja toisto')
    assert any(s.start == ds_before and doc[s.start:s.end] == '  ' for s in suggs)
    assert any(s.start == ds_after and doc[s.start:s.end] == '  ' for s in suggs)
    assert any(s.start == dup_after and doc[s.start:s.end] == 'ja ja' for s in suggs)

    # Capitalized repeated name at start of a later chunk stays suppressed.
    name_pos = doc.index('Díaz Díaz')
    assert not any(s.start == name_pos for s in suggs)
    # Blank-line CRLF breaks must never be reported as double spaces.
    assert not any(
        '\n' in doc[s.start:s.end] and not doc[s.start:s.end].strip(' \t\r\n')
        for s in suggs
    )


def test_short_doc_uses_unsplit_fast_path(monkeypatch):
    gc = _gc_or_skip()
    calls = []
    orig_check = gc.check

    def spy(text):
        calls.append(text)
        return orig_check(text)

    monkeypatch.setattr(pipeline, '_get_gc', lambda: gc)
    monkeypatch.setattr(gc, 'check', spy)

    short = 'Ensimmäinen kappale.\n\nToinen kappale, jossa on  virhe.'
    assert len(short) <= _GC_CHUNK_THRESHOLD
    suggs = _voikko_gc_suggestions(short)
    assert len(calls) == 1
    assert calls[0] == short
    assert any(short[s.start:s.end] == '  ' for s in suggs)


def test_iter_gc_chunks_preserves_exact_offsets_on_oversized_fallbacks():
    nl_para = '\n'.join(f'rivi {i} on pitkä tekstirivi' for i in range(250))
    sp_para = ' '.join(f'sana{i}' for i in range(1000))
    hard_para = 'a' * (_GC_CHUNK_THRESHOLD + 500)
    doc = '\r\n\r\n'.join([nl_para, sp_para, hard_para])

    chunks = list(_iter_gc_chunks(doc))
    assert len(chunks) > 3
    for off, chunk in chunks:
        assert doc[off:off + len(chunk)] == chunk
        assert len(chunk) <= _GC_CHUNK_THRESHOLD
        assert chunk[0] not in ' \t\r\n'


def test_check_text_integration_catches_long_doc_gc_error():
    _gc_or_skip()
    clean_para = 'Kissa istuu matolla ja katsoo ikkunasta ulos. '
    doc = '\n\n'.join([clean_para.strip()] * 220 + ['Lopussa on ja ja virhe.'])
    assert len(doc) > 10_000
    suggs = check_text(doc, use_rules=False, use_spelling=False, use_gc=True)
    dup_pos = doc.index('ja ja')
    assert any(
        s.rule == 'VOIKKO_GC' and s.start == dup_pos and doc[s.start:s.end] == 'ja ja'
        for s in suggs
    )
