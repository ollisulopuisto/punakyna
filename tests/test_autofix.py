"""Kielioppiosumien koneelliset korjausehdotukset (punakyna/autofix.py).

Punakyna saa libvoikolta ehdotuksen osalle GC-koodeista (iso alkukirjain,
ylimääräinen väli). Tämä testaa ne tapaukset, joissa ehdotus puuttuu tai
jossa libvoikon ehdotus rikkoisi tekstin: loppuva sidesana poistetaan ja
URL-, sähköposti- ja polkutunnisteen kirjainkotoa ei ehdoteta korjattavaksi.
"""
import pytest

from punakyna import pipeline
from punakyna.autofix import FIX_CAPITALIZE, FIX_DELETE, gc_fix, is_token_like
from punakyna.pipeline import apply_fixes
from punakyna.voikko_gc import GcError


class _FakeGC:
    """Libvoikon tilalla: palauttaa annetut virheet sellaisinaan."""

    def __init__(self, errors):
        self.errors = list(errors)

    def check(self, text):
        return list(self.errors)


def _suggs(monkeypatch, text, errors):
    monkeypatch.setattr(pipeline, '_get_gc', lambda: _FakeGC(errors))
    return pipeline._voikko_gc_suggestions(text)


# --- Sidesana virkkeen lopussa (koodi 16): poistava korjaus ---

def test_trailing_conjunction_gets_delete_fix(monkeypatch):
    text = 'Osta maitoa, ja.'
    suggs = _suggs(monkeypatch, text, [GcError(code=16, start=13, length=2,
                                               message='Sidesana ei voi olla virkkeen viimeinen sana.')])
    assert len(suggs) == 1
    s = suggs[0]
    assert s.replacements == ['']
    assert (s.start, s.end) == (11, 15), 'korjauksen pitää kattaa myös edeltävä pilkku'
    assert gc_fix(text, 16, 13, 2).kind == FIX_DELETE
    fixed, applied, _ = apply_fixes(text, suggs, severities=('error', 'warning', 'style'))
    assert applied == 1
    assert fixed == 'Osta maitoa.'


@pytest.mark.parametrize('text,start,sep', [
    ('Tämä on loppu. Ja.', 15, '.'),
    ('Osta maitoa; ja.', 13, ';'),
    ('Tämä on loppu: ja.', 15, ':'),
    ('Tämä on loppu – ja.', 16, '–'),
    ('Osta maitoa! ja.', 13, '!'),
    ('Osta maitoa? ja.', 13, '?'),
])
def test_trailing_conjunction_without_a_comma_gets_no_fix(monkeypatch, text, start, sep):
    assert text[start - 2] == sep and text[start - 1] == ' ', (text, start)
    # Ilman pilkkua poistaminen rikkoisi virkkeen: "Tämä on loppu. Ja." ->
    # "Tämä on loppu..", "Osta maitoa; ja." -> "Osta maitoa;.". Nämä jäävät
    # selitykseksi ilman ehdotusta.
    suggs = _suggs(monkeypatch, text, [GcError(code=16, start=start, length=2)])
    assert suggs[0].replacements == []
    assert (suggs[0].start, suggs[0].end) == (start, start + 2)


@pytest.mark.parametrize('text,start,fixed', [
    ('Minä menen ja.', 11, 'Minä menen.'),
    ('Vuonna 2026 ja.', 12, 'Vuonna 2026.'),
])
def test_trailing_conjunction_after_a_word_or_number_gets_the_delete_fix(monkeypatch, text, start, fixed):
    # Sanan tai numeron perässä poisto ei jätä välimerkkiä roikkumaan.
    suggs = _suggs(monkeypatch, text, [GcError(code=16, start=start, length=2)])
    assert suggs[0].replacements == ['']
    assert (suggs[0].start, suggs[0].end) == (start - 1, start + 2)
    assert apply_fixes(text, suggs, severities=('style',))[0] == fixed


def test_conjunction_at_text_start_gets_no_fix(monkeypatch):
    text = 'ja tässä on virhe.'
    suggs = _suggs(monkeypatch, text, [GcError(code=16, start=0, length=2)])
    assert suggs and suggs[0].replacements == []


# --- Tunnisteet eivät ole isolla alkukirjaimen virheitä (koodi 7) ---

@pytest.mark.parametrize('frag', [
    'https://example.org/x',
    'olli@example.com',
    'docs/cli-and-api.md',
    'www.esimerkki.fi',
])
def test_token_like(frag):
    assert is_token_like(frag)


@pytest.mark.parametrize('frag', ['tämä', 'windows', 'Punakynä', 'ja'])
def test_not_token_like(frag):
    assert not is_token_like(frag)


def test_token_span_keeps_the_finding_but_loses_the_fix(monkeypatch):
    # Sähköpostiosoite jää tarkistettavaksi (PR #100 jättää sen tarkoituksella),
    # mutta sen kirjainkotoa ei ehdoteta korjattavaksi.
    text = 'Kirjoita olli@example.com tähän.'
    suggs = _suggs(monkeypatch, text, [GcError(code=7, start=9, length=16,
                                               suggestions=['Olli@example.com'])])
    assert len(suggs) == 1
    assert suggs[0].replacements == []


def test_capitalisation_fix_refuses_tokens():
    # Tunnisteen aloittaminen isolla alkukirjaimella rikkoisi sen.
    for frag in ('https://example.org/x', 'olli@example.com', 'docs/cli-and-api.md'):
        text = 'Katso ' + frag + ' tästä.'
        assert gc_fix(text, 7, 6, len(frag)) is None


# --- Isolla alkukirjaimella: libvoikon ehdotus sailyy, puuttuva tuotetaan ---

def test_capitalisation_keeps_engine_suggestion(monkeypatch):
    text = 'tämä on lause.'
    suggs = _suggs(monkeypatch, text, [GcError(code=7, start=0, length=4,
                                               suggestions=['Tämä'])])
    assert suggs[0].replacements == ['Tämä']
    assert (suggs[0].start, suggs[0].end) == (0, 4)


def test_capitalisation_fallback_when_engine_has_none(monkeypatch):
    text = 'tämä on lause.'
    suggs = _suggs(monkeypatch, text, [GcError(code=7, start=0, length=4)])
    assert suggs[0].replacements == ['Tämä']
    assert gc_fix(text, 7, 0, 4).kind == FIX_CAPITALIZE
    assert apply_fixes(text, suggs, severities=('style',))[0] == 'Tämä on lause.'


def test_no_fix_invented_for_grammar_without_mechanical_correction(monkeypatch):
    text = 'en menee kauppaan.'
    suggs = _suggs(monkeypatch, text, [GcError(code=13, start=0, length=8,
                                               message='Kieltoverbi ja pääverbi eivät sovi yhteen.')])
    assert suggs[0].replacements == []


# --- Ylimääräinen väli välimerkin edessä (koodi 3) ---

def test_space_before_punctuation_fallback(monkeypatch):
    text = 'Tämä on , väärin.'
    suggs = _suggs(monkeypatch, text, [GcError(code=3, start=7, length=2)])
    assert suggs[0].replacements == [',']
    assert (suggs[0].start, suggs[0].end) == (7, 9)


def test_gc_fix_returns_none_for_unknown_code():
    assert gc_fix('Teksti.', 99, 0, 3) is None


# --- Oikealla moottorilla (libvoikko), jos sellainen on asennettu ---

def _gc_or_skip():
    from punakyna.voikko_gc import VoikkoGC
    try:
        return VoikkoGC()
    except Exception as e:  # pragma: no cover - riippuu ymparistosta
        pytest.skip('libvoikko ei ladattavissa: %s' % e)


def test_real_engine_trailing_conjunction_has_delete_fix():
    _gc_or_skip()
    suggs = pipeline.check_text('Osta maitoa, ja.', use_spelling=False, use_rules=False)
    fixes = [s for s in suggs if s.rule == 'VOIKKO_GC' and s.replacements == ['']]
    assert fixes, [s for s in suggs]
    fixed, applied, _ = apply_fixes('Osta maitoa, ja.', suggs, severities=('style',))
    assert applied == 1 and fixed == 'Osta maitoa.'
