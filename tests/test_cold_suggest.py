"""Red-first tests for Roadmap #7 cold voikko.suggest() optimizations."""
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


def _core_key(s):
    return (s.rule, s.category, s.severity, s.start, s.end, s.message)


def test_skip_suggest_skips_code_like_tokens_but_still_spells():
    real = backend_voikko.get_voikko()
    tokens = [
        'voikko.puimula.org',
        'kykymatrisi.md',
        'FooBarBaz',
        'AcceptUnfinishedParagraphsInGc',
        'sanan-toisto-',
        '-xyzzyalku',
        'a' * 29,
    ]
    text = ' '.join(tokens) + ' kirjoitusasuu.'
    spy = _SpyVoikko(real)

    suggs = pipeline.check_text(text, voikko=spy, use_rules=False, use_gc=False)
    by_text = {text[s.start:s.end]: s for s in suggs}

    for tok in tokens:
        assert tok in spy.spell_calls, f'{tok!r} must still call voikko.spell()'
        assert tok not in spy.suggest_calls, f'{tok!r} must skip voikko.suggest()'
        assert tok in by_text, f'{tok!r} must keep SPELL/SPELL_UNKNOWN finding'
        assert by_text[tok].rule in ('SPELL', 'SPELL_UNKNOWN')
        assert by_text[tok].replacements == []

    assert 'kirjoitusasuu' in spy.spell_calls
    assert 'kirjoitusasuu' in spy.suggest_calls
    assert by_text['kirjoitusasuu'].replacements

    # libvoikko splits on '_', so verify snake_case directly via _spelling_suggestions().
    spy_snake = _SpyVoikko(real)
    snake = 'my_snake_var'
    toks = [pipeline._PipelineToken(snake, 0, len(snake), 1, True, snake)]
    snake_suggs = pipeline._spelling_suggestions(snake, 0, toks, spy_snake)
    assert spy_snake.spell_calls == [snake]
    assert spy_snake.suggest_calls == []
    assert len(snake_suggs) == 1
    assert snake_suggs[0].rule == 'SPELL'
    assert snake_suggs[0].replacements == []


def test_skip_suggest_keeps_normal_and_single_hump_words():
    real = backend_voikko.get_voikko()
    # Use unknown words matching the same shapes as GitHub / iPhone / Punakynä
    # plus a genuine misspelled Finnish word and a 28-char token.
    text = 'GitHubx iPhonex Punakynäx kirjoitusasuu ' + ('x' * 28)
    spy = _SpyVoikko(real)

    pipeline.check_text(text, voikko=spy, use_rules=False, use_gc=False)

    for tok in ('GitHubx', 'iPhonex', 'Punakynäx', 'kirjoitusasuu', 'x' * 28):
        assert tok in spy.spell_calls
        assert tok in spy.suggest_calls, f'{tok!r} must still call voikko.suggest()'


def test_skip_suggest_helper_cases():
    skip = pipeline._skip_suggest
    # Skipped
    assert skip('voikko.puimula.org') is True
    assert skip('kykymatrisi.md') is True
    assert skip('my_func_name') is True
    assert skip('AcceptUnfinishedParagraphsInGc') is True
    assert skip('FooBarBaz') is True
    assert skip('sanan-toisto-') is True
    assert skip('-alkuosa') is True
    assert skip('--html') is True
    assert skip('a' * 29) is True
    # Not skipped
    assert skip('GitHub') is False
    assert skip('iPhone') is False
    assert skip('Punakynä') is False
    assert skip('kirjoitusasuu') is False
    assert skip('sana-parivirheitä') is False
    assert skip('a' * 28) is False


def test_use_suggest_false_skips_all_suggest_calls_and_keeps_spell_findings():
    real = backend_voikko.get_voikko()
    text = 'Tämä on kirjoitusasuu ja suomenkielisessa sekä Xyzzytuote.'

    spy_on = _SpyVoikko(real)
    base = pipeline.check_text(text, voikko=spy_on, use_gc=False, use_suggest=True)
    assert spy_on.suggest_calls

    spy_off = _SpyVoikko(real)
    fast = pipeline.check_text(text, voikko=spy_off, use_gc=False, use_suggest=False)
    assert spy_off.suggest_calls == []
    assert spy_off.spell_calls == spy_on.spell_calls
    assert [_core_key(s) for s in fast] == [_core_key(s) for s in base]
    spell_fast = [s for s in fast if s.rule in ('SPELL', 'SPELL_UNKNOWN')]
    assert spell_fast
    assert all(s.replacements == [] for s in spell_fast)


def test_use_suggest_false_does_not_poison_shared_cache():
    text = 'Tämä on kirjoitusasuu.'
    pipeline._SUGGEST_CACHE.clear()
    pipeline._SPELL_CACHE.clear()

    fast = pipeline.check_text(text, use_gc=False, use_suggest=False)
    spell_fast = [s for s in fast if s.rule == 'SPELL']
    assert len(spell_fast) == 1
    assert spell_fast[0].replacements == []
    assert 'kirjoitusasuu' not in pipeline._SUGGEST_CACHE

    full = pipeline.check_text(text, use_gc=False, use_suggest=True)
    spell_full = [s for s in full if s.rule == 'SPELL']
    assert len(spell_full) == 1
    assert spell_full[0].replacements


def test_use_suggest_unlocked_and_spelling_suggestions_accept_flag():
    real = backend_voikko.get_voikko()
    text = 'Tämä on kirjoitusasuu.'
    spy1 = _SpyVoikko(real)
    suggs = pipeline._check_text_unlocked(text, voikko=spy1, use_gc=False, use_suggest=False)
    assert spy1.suggest_calls == []
    assert any(s.rule == 'SPELL' and s.replacements == [] for s in suggs)

    spy2 = _SpyVoikko(real)
    toks = [pipeline._PipelineToken('kirjoitusasuu', 8, 21, 1, True, 'kirjoitusasuu')]
    direct = pipeline._spelling_suggestions(text, 0, toks, spy2, use_suggest=False)
    assert spy2.suggest_calls == []
    assert len(direct) == 1 and direct[0].rule == 'SPELL' and direct[0].replacements == []


def test_cold_suggest_shared_cache_path():
    real = backend_voikko.get_voikko()
    pipeline._SUGGEST_CACHE.clear()
    pipeline._SPELL_CACHE.clear()
    text = (
        'voikko.puimula.org kykymatrisi.md FooBarBaz '
        'AcceptUnfinishedParagraphsInGc sanan-toisto- kirjoitusasuu'
    )
    orig = real.suggest
    seen = []

    def spy_suggest(word):
        seen.append(word)
        return orig(word)

    real.suggest = spy_suggest
    try:
        suggs = pipeline.check_text(text, use_rules=False, use_gc=False)
    finally:
        real.suggest = orig

    assert seen == ['kirjoitusasuu']
    by_text = {text[s.start:s.end]: s for s in suggs}
    for tok in (
        'voikko.puimula.org', 'kykymatrisi.md',
        'FooBarBaz', 'AcceptUnfinishedParagraphsInGc', 'sanan-toisto-',
    ):
        assert tok in by_text
        assert by_text[tok].replacements == []
    assert by_text['kirjoitusasuu'].replacements
