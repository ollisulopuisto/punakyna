# -*- coding: utf-8 -*-
"""Batch 8: `_NUM_HY_HINT` 'sien' fix + strictly intransitive verbs + Voikko-blind sanaparit."""
import pytest

from punakyna.backend_voikko import get_voikko
from punakyna.pipeline import check_text


def _hits(text, rule):
    return [s for s in check_text(text, use_spelling=False, use_gc=False)
            if s.rule == rule]


# --- 1. _NUM_HY_HINT 'sien' gap (TYPO_NUM_HYPHEN plural genitive) ---

@pytest.mark.parametrize('text,expected', [
    ('Vanhojen 3 bittisien koneiden muisti oli pieni.', '3-bittisien'),
    ('Uusien 8 bittisien pelien grafiikka on yksinkertaista.', '8-bittisien'),
    ('Monien 4 sylinterisien moottorien kulutus laski.', '4-sylinterisien'),
    ('Suurten 2 litraisien pullojen myynti kasvoi.', '2-litraisien'),
    ('Korkeiden 5 kerroksisien talojen pihat ovat valoisat.', '5-kerroksisien'),
])
def test_num_hyphen_sien_plural_genitive_flagged(text, expected):
    h = _hits(text, 'TYPO_NUM_HYPHEN')
    assert len(h) == 1, (text, h)
    assert h[0].replacements == [expected]


@pytest.mark.parametrize('text', [
    'Vanhojen 3-bittisien koneiden muisti oli pieni.',
    'Uusien 8-bittisien pelien grafiikka on yksinkertaista.',
    'Monien 4-sylinterisien moottorien kulutus laski.',
    'Suurten 2-litraisien pullojen myynti kasvoi.',
    'Korkeiden 5-kerroksisien talojen pihat ovat valoisat.',
])
def test_num_hyphen_sien_hyphenated_clean(text):
    assert _hits(text, 'TYPO_NUM_HYPHEN') == []


# --- 2. PERFECT_PASSIVE_PARTICIPLE (+18 strictly intransitive verbs) ---

_NEW_INTRANSITIVE = [
    ('vanheta', 'vanhettu', 'vanhennut', 'vanhenneet'),
    ('nuortua', 'nuorruttu', 'nuortunut', 'nuortuneet'),
    ('kuivua', 'kuivuttu', 'kuivunut', 'kuivuneet'),
    ('kastua', 'kastuttu', 'kastunut', 'kastuneet'),
    ('murtua', 'murruttu', 'murtunut', 'murtuneet'),
    ('hajota', 'hajottu', 'hajonnut', 'hajonneet'),
    ('repeytyä', 'repeydytty', 'repeytynyt', 'repeytyneet'),
    ('lohjeta', 'lohjettu', 'lohjennut', 'lohjenneet'),
    ('haljeta', 'haljettu', 'haljennut', 'haljenneet'),
    ('jäähtyä', 'jäähdytty', 'jäähtynyt', 'jäähtyneet'),
    ('lämmetä', 'lämmetty', 'lämmennyt', 'lämmenneet'),
    ('kypsyä', 'kypsytty', 'kypsynyt', 'kypsyneet'),
    ('homehtua', 'homehduttu', 'homehtunut', 'homehtuneet'),
    ('ruostua', 'ruostuttu', 'ruostunut', 'ruostuneet'),
    ('rauhoittua', 'rauhoituttu', 'rauhoittunut', 'rauhoittuneet'),
    ('huolestua', 'huolestuttu', 'huolestunut', 'huolestuneet'),
    ('kyllästyä', 'kyllästytty', 'kyllästynyt', 'kyllästyneet'),
    ('loukkaantua', 'loukkaannuttu', 'loukkaantunut', 'loukkaantuneet'),
]


@pytest.mark.parametrize('verb,pas,sg,pl', _NEW_INTRANSITIVE)
def test_new_intransitive_verbs_voikko_verified(verb, pas, sg, pl):
    voikko = get_voikko()
    tag = f'[Xp]{verb}[X]'
    assert any(
        tag in a.get('FSTOUTPUT', '')
        and a.get('PARTICIPLE') == 'past_active'
        and a.get('NUMBER') == 'singular'
        and a.get('SIJAMUOTO') == 'nimento'
        for a in voikko.analyze(sg)
    ), (verb, sg)
    assert any(
        tag in a.get('FSTOUTPUT', '')
        and a.get('PARTICIPLE') == 'past_active'
        and a.get('NUMBER') == 'plural'
        and a.get('SIJAMUOTO') == 'nimento'
        for a in voikko.analyze(pl)
    ), (verb, pl)


@pytest.mark.parametrize('verb,pas,sg,pl', _NEW_INTRANSITIVE)
def test_new_intransitive_verbs_sg_and_pl_flagged(verb, pas, sg, pl):
    h_sg = _hits(f'Minä olen {pas}.', 'PERFECT_PASSIVE_PARTICIPLE')
    assert len(h_sg) == 1, (verb, pas, h_sg)
    assert h_sg[0].replacements == [sg]

    h_pl = _hits(f'He ovat {pas}.', 'PERFECT_PASSIVE_PARTICIPLE')
    assert len(h_pl) == 1, (verb, pas, h_pl)
    assert h_pl[0].replacements == [pl]


@pytest.mark.parametrize('verb,pas,sg,pl', _NEW_INTRANSITIVE)
def test_new_intransitive_verbs_correct_and_impersonal_clean(verb, pas, sg, pl):
    assert _hits(f'Minä olen {sg}.', 'PERFECT_PASSIVE_PARTICIPLE') == []
    assert _hits(f'He ovat {pl}.', 'PERFECT_PASSIVE_PARTICIPLE') == []
    assert _hits(f'On {pas}.', 'PERFECT_PASSIVE_PARTICIPLE') == []


# --- 3. TYPO_SANAPARI (always-separate Kotus pairs wrongly accepted by Voikko) ---

_NEW_SANAPARI = [
    ('ajanmittaan', 'ajan mittaan'),
    ('aikojensaatossa', 'aikojen saatossa'),
    ('kaikenvaralta', 'kaiken varalta'),
    ('pitkänaikaa', 'pitkän aikaa'),
    ('varmuudenvuoksi', 'varmuuden vuoksi'),
    ('sanasanalta', 'sana sanalta'),
    ('näinmuodoin', 'näin muodoin'),
    ('jollainmuotoa', 'jollain muotoa'),
    ('liianpaljon', 'liian paljon'),
    ('liianvähän', 'liian vähän'),
    ('liianmyöhään', 'liian myöhään'),
    ('kokopäivän', 'koko päivän'),
    ('kokoyön', 'koko yön'),
    ('kokovuoden', 'koko vuoden'),
    ('kokoelämän', 'koko elämän'),
    ('kokomaan', 'koko maan'),
    ('ensinäkemältä', 'ensi näkemältä'),
    ('ensikuulemalta', 'ensi kuulemalta'),
    ('ensisilmäyksellä', 'ensi silmäyksellä'),
    ('ensihetkellä', 'ensi hetkellä'),
    ('ensihetkestä', 'ensi hetkestä'),
    ('ensikatsauksella', 'ensi katsauksella'),
    ('ensituntumalta', 'ensi tuntumalta'),
    ('ensiyrittämällä', 'ensi yrittämällä'),
]


@pytest.mark.parametrize('joined,apart', _NEW_SANAPARI)
def test_new_sanapari_wrongly_accepted_by_voikko(joined, apart):
    assert get_voikko().spell(joined), joined


@pytest.mark.parametrize('joined,apart', _NEW_SANAPARI)
def test_new_sanapari_flagged_and_separate_clean(joined, apart):
    h = _hits(f'Tämä näkyi {joined} selvästi.', 'TYPO_SANAPARI')
    assert len(h) == 1, (joined, h)
    assert h[0].replacements == [apart]
    assert _hits(f'Tämä näkyi {apart} selvästi.', 'TYPO_SANAPARI') == []
