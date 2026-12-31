"""Red-first tests for ignore_words fast-path in punakyna.pipeline."""
from __future__ import annotations

from punakyna import backend_voikko, pipeline


class _SpyVoikko:
    """Wrapper around a real Voikko instance that records spell/suggest calls."""

    def __init__(self, real):
        self._real = real
        self.spell_calls: list[str] = []
        self.suggest_calls: list[str] = []

    def spell(self, word: str) -> bool:
        self.spell_calls.append(word)
        return self._real.spell(word)

    def suggest(self, word: str) -> list[str]:
        self.suggest_calls.append(word)
        return self._real.suggest(word)

    def sentences(self, text: str):
        return self._real.sentences(text)

    def tokens(self, text: str):
        return self._real.tokens(text)

    def analyze(self, word: str):
        return self._real.analyze(word)


def _tuple_key(s):
    return (s.rule, s.category, s.severity, s.start, s.end, s.message, tuple(s.replacements))


def _post_filter_spell(text, suggestions, ignore_words):
    iw = {w.strip().lower() for w in ignore_words if w and w.strip()}
    if not iw:
        return list(suggestions)
    return [
        s for s in suggestions
        if not (s.rule in ('SPELL', 'SPELL_UNKNOWN') and text[s.start:s.end].lower() in iw)
    ]


def test_ignore_words_skips_spell_and_suggest_calls():
    real = backend_voikko.get_voikko()
    text = 'Käytämme Xyzzytuote, öljyxyzz, Äkkivääräxyz ja zqwvbnm sanoja.'
    ignored = {'  XYZZYTUOTE  ', 'ÖLJYXYZZ', 'äkkivääräxyz'}

    spy_base = _SpyVoikko(real)
    base_suggs = pipeline.check_text(text, voikko=spy_base, use_gc=False)
    for w in ('Xyzzytuote', 'öljyxyzz', 'Äkkivääräxyz', 'zqwvbnm'):
        assert w in spy_base.spell_calls
        assert w in spy_base.suggest_calls

    spy_ignored = _SpyVoikko(real)
    ignored_suggs = pipeline.check_text(
        text, voikko=spy_ignored, use_gc=False, ignore_words=ignored
    )

    ignored_lower = {'xyzzytuote', 'öljyxyzz', 'äkkivääräxyz'}
    assert not [w for w in spy_ignored.spell_calls if w.lower() in ignored_lower]
    assert not [w for w in spy_ignored.suggest_calls if w.lower() in ignored_lower]
    assert 'zqwvbnm' in spy_ignored.spell_calls
    assert 'zqwvbnm' in spy_ignored.suggest_calls

    assert [_tuple_key(s) for s in ignored_suggs] == [
        _tuple_key(s) for s in _post_filter_spell(text, base_suggs, ignored)
    ]


def test_ignore_words_finnish_case_folding_and_generator():
    real = backend_voikko.get_voikko()
    text = 'Täällä on ångströmx, Ångströmx, öäåxyz ja ääkkösetxyz sekä zqwvbnm.'
    ignored_list = ['Ångströmx', 'ÖÄÅXYZ', '  ääkkösetxyz  ', '', '   ']

    spy = _SpyVoikko(real)
    suggs = pipeline.check_text(
        text,
        voikko=spy,
        use_gc=False,
        ignore_words=(w for w in ignored_list),
    )

    ignored_lower = {'ångströmx', 'öäåxyz', 'ääkkösetxyz'}
    assert not [w for w in spy.spell_calls if w.lower() in ignored_lower]
    assert not [w for w in spy.suggest_calls if w.lower() in ignored_lower]
    assert 'zqwvbnm' in spy.spell_calls
    assert 'zqwvbnm' in spy.suggest_calls
    spell_texts = {text[s.start:s.end] for s in suggs if s.rule in ('SPELL', 'SPELL_UNKNOWN')}
    assert spell_texts == {'zqwvbnm'}


def test_ignore_words_exact_parity_vs_post_filter():
    cases = [
        (
            'Käytämme Xyzzytuote ja  ostamme 10kg perunoita. Ja ja ääkkösetxyz.',
            {'xyzzytuote', 'Ääkkösetxyz'},
        ),
        (
            'Minä ovat kotona ja käytän Öljyxyzz sekä ångströmx.',
            ['öljyxyzz', '  ÅNGSTRÖMX '],
        ),
        (
            'Tämä on hyvä  esimerkki.\r\nJa tässä virheellinen kirjoitusasuu 🎉 öljy.',
            {'kirjoitusasuu'},
        ),
        (
            'Tämä on hyvä  esimerkki.\r\nJa tässä virheellinen kirjoitusasuu 🎉 öljy.',
            {'', '   '},
        ),
    ]
    for text, iw in cases:
        base = pipeline.check_text(text)
        expected = _post_filter_spell(text, base, iw)
        got = pipeline.check_text(text, ignore_words=iw)
        assert [_tuple_key(s) for s in got] == [_tuple_key(s) for s in expected], (
            f'Parity mismatch for {text!r} with ignore_words={iw!r}'
        )


def test_ignore_words_does_not_skip_rules_or_voikko_gc():
    real = backend_voikko.get_voikko()
    text = 'Minä käytän xyzzytuote xyzzytuote  ja ostan 10kg öljyä.'
    spy = _SpyVoikko(real)

    suggs = pipeline.check_text(text, voikko=spy, ignore_words={'XYZZYTUOTE'})

    assert not [w for w in spy.spell_calls if w.lower() == 'xyzzytuote']
    assert not [w for w in spy.suggest_calls if w.lower() == 'xyzzytuote']
    rules = {s.rule for s in suggs}
    assert 'SPELL' not in rules
    assert 'SPELL_UNKNOWN' not in rules
    assert 'DOUBLE_WORD' in rules
    assert 'VOIKKO_GC' in rules
    assert 'TYPO_UNIT_SPACE' in rules


def test_check_text_unlocked_backwards_compatible():
    text = 'Käytämme Xyzzytuote ja zqwvbnm.'
    got = pipeline._check_text_unlocked(text, use_gc=False)
    words = {text[s.start:s.end] for s in got if s.rule in ('SPELL', 'SPELL_UNKNOWN')}
    assert {'Xyzzytuote', 'zqwvbnm'} <= words


def test_ignore_words_empty_or_whitespace_still_checks_spelling():
    real = backend_voikko.get_voikko()
    text = 'Tässä on zqwvbnm sana.'
    spy = _SpyVoikko(real)
    suggs = pipeline.check_text(text, voikko=spy, use_gc=False, ignore_words={'', '   '})
    assert 'zqwvbnm' in spy.spell_calls
    assert 'zqwvbnm' in spy.suggest_calls
    assert any(s.rule == 'SPELL' and text[s.start:s.end] == 'zqwvbnm' for s in suggs)
