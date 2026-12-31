"""Tests for opt-in paragraph-level STYLE_REPETITION (Grammar Inventory row 22)."""
from types import SimpleNamespace

import pytest

from punakyna import pipeline
from punakyna.registry import BY_ID, REGISTRY
from punakyna.rules import Suggestion
from punakyna.style import StyleProfile, check_repetition


def _tok(word, start=0):
    return SimpleNamespace(
        text=word,
        lower=word.lower(),
        start=start,
        end=start + len(word),
        is_word=True,
    )


def _rep_hits(text, style_profile=None, **kw):
    return [
        s for s in pipeline.check_text(
            text,
            use_rules=kw.pop('use_rules', False),
            use_spelling=kw.pop('use_spelling', False),
            use_gc=kw.pop('use_gc', False),
            style_profile=style_profile,
            **kw,
        )
        if s.rule == 'STYLE_REPETITION'
    ]


def test_off_by_default_and_presets_unchanged():
    text = 'Yritys kasvoi. Yritys palkkasi. Yritys muutti.'
    assert _rep_hits(text) == []
    for preset_name in ('standard', 'writing', 'virkakieli', 'selkokieli'):
        p = StyleProfile.preset(preset_name)
        assert p.detect_repetition is False
        assert _rep_hits(text, style_profile=p) == []
    assert StyleProfile.preset('standard') == StyleProfile()


def test_profile_validation_and_enabled():
    p = StyleProfile.from_value({'detect_repetition': True})
    assert p.detect_repetition is True
    assert p.enabled is True
    assert StyleProfile().enabled is False
    for bad in (1, 0, 'yes', None, []):
        with pytest.raises(ValueError):
            StyleProfile.from_value({'detect_repetition': bad})


def test_two_consecutive_no_hit_three_and_four_hit():
    two = 'Yritys kasvoi. Yritys palkkasi.'
    assert _rep_hits(two, style_profile={'detect_repetition': True}) == []

    three = 'Yritys kasvoi. Yritys palkkasi. Yritys muutti.'
    hits = _rep_hits(three, style_profile={'detect_repetition': True})
    assert len(hits) == 1
    h = hits[0]
    assert h.rule == 'STYLE_REPETITION'
    assert h.category == 'style'
    assert h.severity == 'style'
    assert h.replacements == []
    assert three[h.start:h.end] == 'Yritys'
    assert h.start == three.rfind('Yritys')
    assert 'yritys' in h.message.lower()
    assert '3.' in h.message

    four = 'Yritys kasvoi. Yritys palkkasi. Yritys muutti. Yritys voitti.'
    hits4 = _rep_hits(four, style_profile={'detect_repetition': True})
    assert len(hits4) == 2
    assert [four[s.start:s.end] for s in hits4] == ['Yritys', 'Yritys']
    assert '3.' in hits4[0].message and '4.' in hits4[1].message


def test_case_insensitive_opener_matching():
    text = 'Yritys kasvoi. yritys palkkasi. YRITYS muutti.'
    hits = _rep_hits(text, style_profile={'detect_repetition': True})
    assert len(hits) == 1
    assert text[hits[0].start:hits[0].end] == 'YRITYS'


def test_paragraph_breaks_reset_run_single_newline_keeps_it():
    blank = 'Yritys kasvoi.\n\nYritys palkkasi. Yritys muutti.'
    assert _rep_hits(blank, style_profile={'detect_repetition': True}) == []

    spaces_blank = 'Yritys kasvoi. Yritys palkkasi.\n   \t\nYritys muutti.'
    assert _rep_hits(spaces_blank, style_profile={'detect_repetition': True}) == []

    crlf_blank = 'Yritys kasvoi. Yritys palkkasi.\r\n\r\nYritys muutti.'
    assert _rep_hits(crlf_blank, style_profile={'detect_repetition': True}) == []

    single_nl = 'Yritys kasvoi.\nYritys palkkasi.\nYritys muutti.'
    hits = _rep_hits(single_nl, style_profile={'detect_repetition': True})
    assert len(hits) == 1
    assert single_nl[hits[0].start:hits[0].end] == 'Yritys'
    assert hits[0].start == single_nl.rfind('Yritys')


def test_quotes_and_urls_reset_run():
    bridged = 'Yritys kasvoi. "Yritys myi." Yritys palkkasi. Yritys muutti.'
    assert _rep_hits(bridged, style_profile={'detect_repetition': True}) == []

    after_quote = 'Yritys kasvoi. "Lainaus." Yritys palkkasi. Yritys muutti. Yritys voitti.'
    hits = _rep_hits(after_quote, style_profile={'detect_repetition': True})
    assert len(hits) == 1
    assert hits[0].start == after_quote.rfind('Yritys')

    multi_quote = '"Yritys kasvoi. Yritys myi. Yritys palkkasi."'
    assert _rep_hits(multi_quote, style_profile={'detect_repetition': True}) == []

    with_url = 'Yritys kasvoi. Yritys katsoi https://example.com sivua. Yritys palkkasi. Yritys muutti.'
    assert _rep_hits(with_url, style_profile={'detect_repetition': True}) == []

    with_code = 'Yritys kasvoi. `Yritys` myi. Yritys palkkasi. Yritys muutti.'
    assert _rep_hits(with_code, style_profile={'detect_repetition': True}) == []


def test_stopwords_short_words_and_digits_skipped_and_reset():
    samples = [
        'Kun sataa. Kun tuulee. Kun myrskyää.',
        'Se kasvoi. Se myi. Se muutti.',
        'On aika. On hetki. On päivä.',
        'Että tämä. Että tuo. Että nämä.',
        'Myös Matti tuli. Myös Liisa tuli. Myös Pekka tuli.',
        'Lisäksi sataa. Lisäksi tuulee. Lisäksi palelee.',
        'AI kehittyy. AI oppii. AI auttaa.',
        '2024 oli hyvä. 2024 oli lämmin. 2024 oli pitkä.',
        'Yritys kasvoi. Se myi. Yritys palkkasi. Yritys muutti.',
        'Yritys kasvoi. 100 ihmistä tuli. Yritys palkkasi. Yritys muutti.',
    ]
    for s in samples:
        assert _rep_hits(s, style_profile={'detect_repetition': True}) == [], s


def test_direct_check_repetition_gap_in_text():
    text = 'Talo paloi.\n\nTalo rakennettiin. Talo maalattiin.'
    spans = [
        (0, 'Talo paloi.', [_tok('Talo')]),
        (13, 'Talo rakennettiin.', [_tok('Talo')]),
        (32, 'Talo maalattiin.', [_tok('Talo')]),
    ]
    assert check_repetition(text, spans, {'detect_repetition': True}) == []
    assert check_repetition(text, spans, {'detect_repetition': False}) == []

    same_para = 'Talo paloi. Talo rakennettiin. Talo maalattiin.'
    spans2 = [
        (0, 'Talo paloi.', [_tok('Talo')]),
        (12, 'Talo rakennettiin.', [_tok('Talo')]),
        (31, 'Talo maalattiin.', [_tok('Talo')]),
    ]
    res = check_repetition(same_para, spans2, {'detect_repetition': True})
    assert len(res) == 1
    assert res[0].start == 31 and res[0].end == 35


def test_grammar_or_spelling_wins_over_style_repetition(monkeypatch):
    text = 'Yritzs kasvoi. Yritzs palkkasi. Yritzs muutti.'
    pos = text.rfind('Yritzs')
    monkeypatch.setattr(pipeline, '_voikko_gc_suggestions', lambda t: [
        Suggestion('GRAMMAR', 'grammar', 'error', pos, pos + 6, 'grammar'),
    ])
    res = pipeline.check_text(
        text,
        use_rules=False,
        use_spelling=False,
        use_gc=True,
        style_profile={'detect_repetition': True},
    )
    assert [s.rule for s in res] == ['GRAMMAR']


def test_registry_entry_for_style_repetition():
    assert len(REGISTRY) >= 79
    assert sum(1 for r in REGISTRY if r.source_status == 'verified') >= 75
    assert sum(1 for r in REGISTRY if r.source_status == 'chapter') == 0
    assert sum(1 for r in REGISTRY if r.source_status == 'engine') == 4

    spec = BY_ID['STYLE_REPETITION']
    assert spec.layer == 'style'
    assert spec.category == 'Repetition (style)'
    assert spec.severity == 'style'
    assert spec.default_on is False
    assert spec.source_status == 'verified'
    assert spec.sources == ('https://kielitoimistonohjepankki.fi/virkakieli/',)
    assert spec.tests == ('test_repetition_style.py',)
