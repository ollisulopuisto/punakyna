"""Pilkkukorjaus ", <sana>" korvaa myös sanaa edeltävän välin, joten
korjauksen hyväksyminen tuottaa "kanssa, koska" eikä "kanssa , koska"
(jonka Voikko sitten liputtaa ylimääräisenä välinä)."""
from punakyna.pipeline import check_text

RULES = ('PUNCT_COMMA_SUBORD', 'PUNCT_COMMA_RELATIVE',
         'PUNCT_COMMA_RINNASTUS', 'PUNCT_COMMA_MUTTA_VAAN')


def apply(text, s):
    return text[:s.start] + s.replacements[0] + text[s.end:]


def test_accepting_comma_fix_leaves_no_space_before_comma():
    cases = ('Hän ei tullut koska oli väsynyt.',
             'Mietin pitkään mitä tekisin tämän asian kanssa koska se oli tärkeä.',
             'Tämä on talo joka rakennettiin viime vuonna.',
             'Hän lähti kotiin mutta Liisa jäi juhliin.')
    seen = set()
    for t in cases:
        for s in check_text(t, use_spelling=False):
            if s.rule not in RULES:
                continue
            seen.add(s.rule)
            fixed = apply(t, s)
            assert ' ,' not in fixed, (s.rule, fixed)
            assert [x for x in check_text(fixed, use_spelling=False)
                    if 'väli välimerkin' in x.message] == [], fixed
    assert 'PUNCT_COMMA_SUBORD' in seen


def test_span_never_swallows_a_quote_or_bracket():
    t = 'Hän sanoi "ei" koska oli väsynyt.'
    for s in check_text(t, use_spelling=False):
        if s.rule in RULES:
            assert '"' not in t[s.start:s.end], t[s.start:s.end]
