"""A comma quick fix should replace the gap, not just the conjunction (#67)."""
import pytest

from punakyna.pipeline import check_text


@pytest.mark.parametrize(('rule', 'left', 'word', 'right'), [
    ('SUBORD', 'Mietin pitkään mitä tekisin tämän asian kanssa', 'koska', 'se oli tärkeä.'),
    ('RELATIVE', 'Tämä on talo', 'joka', 'rakennettiin viime vuonna.'),
    ('RINNASTUS', 'Kirja myi hyvin', 'ja', 'kustantaja painoi lisää.'),
    ('MUTTA_VAAN', 'Mies tuli kotiin', 'mutta', 'nainen lähti töihin.'),
    ('MUTTA_VAAN', 'Yritys ei vastaa', 'vaan', 'he ovat itse vastuussa.'),
], ids=["original-koska", "joka", "ja", "mutta", "vaan"])
@pytest.mark.parametrize('gap', [' ', '  ', '\t', '\u00a0'], ids=['space', 'two-spaces', 'tab', 'nbsp'])
@pytest.mark.parametrize('prefix', ['', 'Näin kävi 😀. '], ids=['first', 'after-emoji'])
def test_comma_quick_fix_replaces_gap_only(rule, left, word, right, gap, prefix):
    boundary = prefix + left
    text = f'{boundary}{gap}{word} {right}'
    rule = f'PUNCT_COMMA_{rule}'
    matches = [s for s in check_text(text, use_spelling=False) if s.rule == rule]
    assert len(matches) == 1
    (suggestion,) = matches
    assert suggestion.start == len(boundary)
    assert suggestion.end == len(boundary + gap + word)
    fixed = text[:suggestion.start] + suggestion.replacements[0] + text[suggestion.end:]
    assert fixed == f'{boundary}, {word} {right}'
    assert not any(s.rule == rule for s in check_text(fixed, use_spelling=False))
