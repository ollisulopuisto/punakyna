"""Aitojen virheiden arvioinnin (eval/RESULTS.md, dev-osa) paljastamat puutteet."""
import pytest

from punakyna.cli import build_parser
from punakyna.pipeline import check_text


def _hits(text, rule):
    return [(text[s.start:s.end], s.replacements) for s in check_text(text) if s.rule == rule]


@pytest.mark.parametrize('text,word,fix', [
    ('Sielllä oli hiljaista.', 'Sielllä', 'Siellä'),
    ('Hän syntyi Itävalllan pääkaupungissa.', 'Itävalllan', 'Itävallan'),
    ('Matka jatkui Pohjois-Italiasssa junalla.', 'Pohjois-Italiasssa', 'Pohjois-Italiassa'),
    ('Kirjalllisuus on tärkeää.', 'Kirjalllisuus', 'Kirjallisuus'),
])
def test_capitalised_triple_letter_is_a_spelling_error(text, word, fix):
    hits = _hits(text, 'SPELL')
    assert [h[0] for h in hits] == [word]
    assert hits[0][1][0] == fix


def test_triple_letter_is_flagged_without_suggestions():
    hits = [s for s in check_text('Sielllä oli hiljaista.', use_suggest=False) if s.rule == 'SPELL']
    assert len(hits) == 1


@pytest.mark.parametrize('text', [
    'Tapasin Rafalenin eilen.', 'Hän asuu Killingtonissa.', 'Kuningas Kustaa III hallitsi.',
    'Kävin sivulla Www ja luin.', 'Hmmm, en tiedä.', 'Linja-auto Aaa-alue on suljettu.',
])
def test_names_and_short_strings_stay_informational(text):
    assert _hits(text, 'SPELL') == []


@pytest.mark.parametrize('text', [
    'Lehden roolin lisäksi sillä oli myös ideologinen tehtävä.',
    'Aluksi sillä oli vain kolme jäsentä.',
    'Vuonna 1990 sillä oli noin sata työntekijää.',
])
def test_pronoun_silla_is_not_a_conjunction(text):
    assert _hits(text, 'PUNCT_COMMA_RINNASTUS') == []


def test_conjunction_silla_is_still_found():
    assert _hits('Hän lähti aikaisin kotoa sillä oli jo myöhä.', 'PUNCT_COMMA_RINNASTUS')


@pytest.mark.parametrize('text,n', [
    ('Leveys on esimerkiksi mm tai cm.', 0),
    ('Yksikkö voi olla kuten mm tai cm.', 0),
    ('Hedelmiä, esimerkiksi mm. omena, on paljon.', 1),
    ('Eläimet, kuten mm. kissa, nukkuvat.', 1),
])
def test_mm_is_millimetres_without_a_full_stop(text, n):
    assert len(_hits(text, 'STYLE_PLEONASM')) == n


def test_ignore_words_help_mentions_kotus_compounds():
    action = next(a for a in build_parser()._actions if '--ignore-words' in a.option_strings)
    assert 'Kotus' in action.help and 'SPELL' in action.help
